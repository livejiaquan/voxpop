from __future__ import annotations

import re

from ..models import Item, Status
from ..tree import build_tree
from .base import Capability, Source

PUBLIC = "https://public.api.bsky.app/xrpc"
PDS = "https://bsky.social/xrpc"


class Bluesky(Source):
    audience = "English microblogs; journalists, researchers, tech; read threads by link, search needs an app password"
    name = "bluesky"
    label = "Bluesky"
    via = "public_api"
    caps = Capability(search=True, thread=True, feed=True)
    env_vars = ("BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD")
    hosts = ("bsky.app",)
    notes = ("Public AppView API, no account. If Bluesky refuses anonymous search, set BLUESKY_HANDLE and an "
             "app password (Settings > App passwords) and voxpop will use the official API with it.")

    _session: dict | None = None

    def _auth_headers(self) -> dict | None:
        if self._session:
            return {"Authorization": f"Bearer {self._session['accessJwt']}"}
        handle, pw = self.env("BLUESKY_HANDLE"), self.env("BLUESKY_APP_PASSWORD")
        if not (handle and pw):
            return None
        try:
            r = self.fetcher.post(f"{PDS}/com.atproto.server.createSession",
                                  json={"identifier": handle, "password": pw})
        except Exception:
            return None
        if r.status_code != 200:
            return None
        self._session = r.json()
        return {"Authorization": f"Bearer {self._session['accessJwt']}"}

    def _call(self, action: str, method: str, params: dict):
        resp, bad = self.get(action, f"{PUBLIC}/{method}", params=params)
        if bad and bad.status in (Status.BLOCKED, Status.LOGIN_REQUIRED):
            headers = self._auth_headers()
            if headers:
                resp, bad = self.get(action, f"{PDS}/{method}", params=params, headers=headers)
                if not bad:
                    return resp, None, "official_api"
            elif not bad.note or "BLUESKY" not in bad.note:
                bad.status = Status.NEEDS_CREDENTIALS
                bad.note = (f"{bad.note}. Bluesky refused anonymous access; set BLUESKY_HANDLE and "
                            "BLUESKY_APP_PASSWORD (an app password, not your main password)")
        return resp, bad, "public_api"

    def _post(self, p: dict) -> Item:
        rec = p.get("record") or {}
        handle = (p.get("author") or {}).get("handle")
        rkey = p.get("uri", "").rsplit("/", 1)[-1]
        return Item(
            source=self.name, id=p.get("uri", ""),
            url=f"https://bsky.app/profile/{handle}/post/{rkey}" if handle else None,
            author=handle, text=rec.get("text", ""), created_at=rec.get("createdAt"),
            score=p.get("likeCount"), reply_count=p.get("replyCount"),
            extra={k: p[k] for k in ("repostCount", "quoteCount") if p.get(k) is not None},
        )

    def default_search_skip(self):
        if self.missing_credentials_for_search():
            return "Bluesky search refuses anonymous access; set BLUESKY_HANDLE and BLUESKY_APP_PASSWORD"
        return None

    def missing_credentials_for_search(self) -> bool:
        return not (self.env("BLUESKY_HANDLE") and self.env("BLUESKY_APP_PASSWORD"))

    def search(self, query: str, limit: int = 10, sort: str = "top", **_):
        params = {"q": query, "limit": min(limit, 100), "sort": "latest" if sort in ("recent", "new", "latest") else "top"}
        resp, bad, via = self._call("search", "app.bsky.feed.searchPosts", params)
        if bad:
            bad.query = {"q": query}
            return bad
        items = [self._post(p) for p in resp.json().get("posts", [])][:limit]
        return self.result("search", Status.OK if items else Status.EMPTY, items=items, via=via,
                           query={"q": query, "sort": params["sort"]})

    def feed(self, target: str, limit: int = 20, **_):
        actor = (target or "").lstrip("@").strip()
        if not actor:
            return self.result("feed", Status.UNSUPPORTED, note="give a handle, e.g. 'bsky.app'")
        resp, bad, via = self._call("feed", "app.bsky.feed.getAuthorFeed",
                                    {"actor": actor, "limit": min(limit, 100), "filter": "posts_no_replies"})
        if bad:
            return bad
        items = [self._post(f["post"]) for f in resp.json().get("feed", []) if f.get("post")][:limit]
        return self.result("feed", Status.OK if items else Status.EMPTY, items=items, via=via, query={"actor": actor})

    @staticmethod
    def to_at_uri(ref: str) -> str | None:
        ref = ref.strip().removeprefix("bluesky:")
        if ref.startswith("at://"):
            return ref
        m = re.search(r"bsky\.app/profile/([^/]+)/post/([\w]+)", ref)
        return f"at://{m.group(1)}/app.bsky.feed.post/{m.group(2)}" if m else None

    def thread(self, ref: str, max_comments: int = 200, **_):
        uri = self.to_at_uri(ref)
        if not uri:
            return self.result("thread", Status.UNSUPPORTED, note=f"not a Bluesky post: {ref}")
        resp, bad, via = self._call("thread", "app.bsky.feed.getPostThread", {"uri": uri, "depth": 10, "parentHeight": 0})
        if bad:
            return bad
        root, truncated = build_tree(
            resp.json().get("thread") or {},
            lambda n: self._post(n["post"]) if n and "post" in n else None,  # skips notFound/blocked posts
            lambda n: n.get("replies"), max_comments)
        if not root:
            return self.result("thread", Status.NOT_FOUND, note="post not found or not visible")
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root], via=via,
                           truncated=truncated, query={"uri": uri},
                           note=f"stopped at max_comments={max_comments}" if truncated else None)
