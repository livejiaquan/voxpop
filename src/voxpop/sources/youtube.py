from __future__ import annotations

import re

from ..models import Item, Status
from .base import Capability, Source

API = "https://www.googleapis.com/youtube/v3"
_VID = re.compile(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([\w-]{11})")


class YouTube(Source):
    audience = "Video comments on any topic, any language (needs YOUTUBE_API_KEY)"
    name = "youtube"
    label = "YouTube"
    via = "official_api"
    caps = Capability(search=True, thread=True)
    env_vars = ("YOUTUBE_API_KEY",)
    requires_env = True
    hosts = ("youtube.com", "youtu.be")
    notes = ("Official YouTube Data API v3 with your own free API key (Google Cloud console). "
             "Comments cost 1 quota unit per 100; search costs more, so prefer reading known videos.")

    def _need_key(self, action):
        return self.result(action, Status.NEEDS_CREDENTIALS,
                           note="set YOUTUBE_API_KEY (free, from Google Cloud console > APIs > YouTube Data API v3)")

    def search(self, query: str, limit: int = 10, sort: str = "top", **_):
        key = self.env("YOUTUBE_API_KEY")
        if not key:
            return self._need_key("search")
        resp, bad = self.get("search", f"{API}/search", params={
            "part": "snippet", "type": "video", "q": query, "maxResults": min(limit, 50),
            "order": "date" if sort in ("recent", "new", "latest") else "relevance", "key": key})
        if bad:
            return bad
        items = []
        for v in resp.json().get("items", []):
            sn, vid = v.get("snippet", {}), v.get("id", {}).get("videoId")
            items.append(Item(source=self.name, id=vid, url=f"https://www.youtube.com/watch?v={vid}",
                              author=sn.get("channelTitle"), title=sn.get("title"),
                              text=sn.get("description", ""), created_at=sn.get("publishedAt")))
        return self.result("search", Status.OK if items else Status.EMPTY, items=items, query={"q": query})

    def thread(self, ref: str, max_comments: int = 200, **_):
        key = self.env("YOUTUBE_API_KEY")
        if not key:
            return self._need_key("thread")
        m = _VID.search(ref) or re.fullmatch(r"([\w-]{11})", ref.strip())
        if not m:
            return self.result("thread", Status.UNSUPPORTED, note=f"not a YouTube video: {ref}")
        vid = m.group(1)
        resp, bad = self.get("thread", f"{API}/videos", params={"part": "snippet,statistics", "id": vid, "key": key})
        if bad:
            return bad
        vids = resp.json().get("items", [])
        if not vids:
            return self.result("thread", Status.NOT_FOUND, note="video not found or private")
        sn, st = vids[0]["snippet"], vids[0].get("statistics", {})
        root = Item(source=self.name, id=vid, url=f"https://www.youtube.com/watch?v={vid}",
                    author=sn.get("channelTitle"), title=sn.get("title"), text=sn.get("description", ""),
                    created_at=sn.get("publishedAt"),
                    score=int(st["likeCount"]) if st.get("likeCount") else None,
                    reply_count=int(st["commentCount"]) if st.get("commentCount") else None,
                    extra={"views": int(st["viewCount"]) if st.get("viewCount") else None})
        token, kept = None, 0
        while kept < max_comments:
            params = {"part": "snippet,replies", "videoId": vid, "maxResults": 100, "order": "relevance",
                      "textFormat": "plainText", "key": key}
            if token:
                params["pageToken"] = token
            resp, bad = self.get("thread", f"{API}/commentThreads", params=params)
            if bad:
                if "commentsDisabled" in (bad.note or "") or kept == 0 and bad.status == Status.BLOCKED:
                    return self.result("thread", Status.PARTIAL, items=[root], note=f"video only; comments: {bad.note}")
                return self.result("thread", Status.PARTIAL, items=[root], note=bad.note)
            data = resp.json()
            for t in data.get("items", []):
                if kept >= max_comments:
                    break
                top = t["snippet"]["topLevelComment"]["snippet"]
                c = Item(source=self.name, id=t["id"], author=top.get("authorDisplayName"),
                         text=top.get("textDisplay", ""), created_at=top.get("publishedAt"),
                         score=top.get("likeCount"), reply_count=t["snippet"].get("totalReplyCount"))
                for r in (t.get("replies") or {}).get("comments", []):
                    rs = r["snippet"]
                    c.replies.append(Item(source=self.name, id=r["id"], author=rs.get("authorDisplayName"),
                                          text=rs.get("textDisplay", ""), created_at=rs.get("publishedAt"),
                                          score=rs.get("likeCount")))
                root.replies.append(c)
                kept += 1
            token = data.get("nextPageToken")
            if not token:
                break
        truncated = bool(token) and kept >= max_comments
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root],
                           truncated=truncated, query={"video": vid})
