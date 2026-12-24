from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from ..models import Item, Status
from .base import Capability, Source

BASE = "https://www.ptt.cc"
TW = timezone(timedelta(hours=8))
_COOKIE_HEADER = {"Cookie": "over18=1"}  # the "I am over 18" button on boards like Gossiping; no account involved


def _nrec(s: str) -> int | None:
    s = (s or "").strip()
    if not s:
        return 0
    if s == "爆":
        return 100
    if s.startswith("X"):
        rest = s[1:]
        return -100 if rest == "X" else -10 * int(rest) if rest.isdigit() else None
    return int(s) if s.isdigit() else None


def _parse_time(s: str) -> str | None:
    try:
        dt = datetime.strptime(s.strip(), "%a %b %d %H:%M:%S %Y").replace(tzinfo=TW)
        return dt.astimezone(timezone.utc).isoformat()
    except (ValueError, AttributeError):
        return None


class PTT(Source):
    audience = "Taiwanese general forum in Traditional Chinese; pick a board: Gossiping (news), Soft_Job/Tech_Job (tech jobs), Stock, MobileComm, car, Lifeismoney"
    name = "ptt"
    label = "PTT"
    via = "public_html"
    caps = Capability(search=True, thread=True, feed=True)
    hosts = ("ptt.cc",)
    notes = ("Reads the public web version at www.ptt.cc. No account. Search and feed need a board "
             "(e.g. board='Soft_Job'); search supports PTT syntax like 'author:xxx' or 'recommend:50'.")

    def _list_page(self, action: str, url: str, params: dict | None = None):
        resp, bad = self.get(action, url, params=params, headers=_COOKIE_HEADER)
        if bad:
            return None, None, bad
        soup = BeautifulSoup(resp.text, "html.parser")
        if not soup.select("div.r-ent") and not soup.select("#main-container"):
            return None, None, self.result(action, Status.ERROR, note="page did not look like a PTT board list")
        ents = soup.select("div.r-ent")
        sep = soup.select_one("div.r-list-sep")
        if sep:  # posts below the separator are pinned announcements, not new posts
            pinned = {id(e) for e in sep.find_all_next("div", class_="r-ent")}
            ents = [e for e in ents if id(e) not in pinned]
        items = []
        for ent in ents:
            a = ent.select_one("div.title a")
            if not a:
                continue  # deleted post
            href = a.get("href", "")
            items.append(Item(
                source=self.name, id="/".join(href.strip("/").split("/")[1:3]).removesuffix(".html"),
                url=BASE + href, title=a.get_text(strip=True),
                author=(ent.select_one("div.meta div.author") or a).get_text(strip=True) or None,
                score=_nrec(ent.select_one("div.nrec").get_text() if ent.select_one("div.nrec") else ""),
                extra={"date": ent.select_one("div.meta div.date").get_text(strip=True)} if ent.select_one("div.meta div.date") else {},
            ))
        prev = None
        for btn in soup.select("div.btn-group-paging a"):
            if "上頁" in btn.get_text() and btn.get("href"):
                prev = BASE + btn["href"]
        return items, prev, None

    def _collect(self, action: str, url: str, params: dict | None, limit: int, newest_first: bool):
        out: list[Item] = []
        pages = 0
        while url and len(out) < limit and pages < 5:
            items, prev, bad = self._list_page(action, url, params)
            if bad:
                if out and bad.status == Status.NOT_FOUND:
                    break  # ran past the last page
                if out:
                    return self.result(action, Status.PARTIAL, items=out[:limit], note=bad.note)
                return bad
            out.extend(reversed(items) if newest_first else items)
            url, params, pages = prev, None, pages + 1
        status = Status.OK if out else Status.EMPTY
        return self.result(action, status, items=out[:limit])

    def feed(self, target: str = "", limit: int = 20, **_):
        board = (target or "").strip().strip("/")
        if not board:
            return self.result("feed", Status.UNSUPPORTED, note="give a board name, e.g. 'Gossiping' or 'Soft_Job'")
        r = self._collect("feed", f"{BASE}/bbs/{board}/index.html", None, limit, newest_first=True)
        r.query = {"board": board}
        return r

    def search(self, query: str, limit: int = 10, board: str | None = None, **_):
        if not board:
            return self.result("search", Status.UNSUPPORTED,
                               note="PTT search runs inside one board; give a board, e.g. Gossiping (MCP: board=, CLI: --board)")
        r = self._collect("search", f"{BASE}/bbs/{board}/search", {"q": query}, limit, newest_first=False)
        r.query = {"q": query, "board": board}
        return r

    def thread(self, ref: str, max_comments: int = 500, **_):
        url = ref if ref.startswith("http") else None
        if not url:
            m = re.fullmatch(r"(?:ptt:)?([\w-]+)/(M\.\d+\.A\.\w+)", ref.strip())
            if not m:
                return self.result("thread", Status.UNSUPPORTED, note=f"not a PTT article: {ref}")
            url = f"{BASE}/bbs/{m.group(1)}/{m.group(2)}.html"
        resp, bad = self.get("thread", url, headers=_COOKIE_HEADER)
        if bad:
            return bad
        soup = BeautifulSoup(resp.text, "html.parser")
        main = soup.select_one("#main-content")
        if not main:
            return self.result("thread", Status.ERROR, note="page did not look like a PTT article")
        meta = {}
        for line in main.select("div.article-metaline, div.article-metaline-right"):
            tag, val = line.select_one(".article-meta-tag"), line.select_one(".article-meta-value")
            if tag and val:
                meta[tag.get_text(strip=True)] = val.get_text(strip=True)
        pushes = main.select("div.push")
        replies, up, down = [], 0, 0
        for i, p in enumerate(pushes):
            tag = (p.select_one(".push-tag").get_text(strip=True) if p.select_one(".push-tag") else "")
            up += tag == "推"
            down += tag == "噓"
            if len(replies) >= max_comments:
                continue
            content = p.select_one(".push-content")
            replies.append(Item(
                source=self.name, id=f"{i + 1}",
                author=p.select_one(".push-userid").get_text(strip=True) if p.select_one(".push-userid") else None,
                text=(content.get_text() if content else "").lstrip(":").strip(),
                extra={"tag": tag, "time": p.select_one(".push-ipdatetime").get_text(strip=True) if p.select_one(".push-ipdatetime") else None},
            ))
        for el in main.select("div.article-metaline, div.article-metaline-right, div.push"):
            el.decompose()
        body = main.get_text()
        body = body.split("\n※ 發信站")[0].rstrip().rstrip("-").rstrip()
        board = meta.get("看板") or url.split("/bbs/")[-1].split("/")[0]
        aid = url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".html")
        root = Item(
            source=self.name, id=f"{board}/{aid}", url=url, author=meta.get("作者"),
            title=meta.get("標題"), text=body.strip(), created_at=_parse_time(meta.get("時間", "")),
            score=up - down, reply_count=len(pushes), replies=replies,
            extra={"board": board, "push": up, "boo": down, "arrow": len(pushes) - up - down},
        )
        truncated = len(pushes) > len(replies)
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root],
                           truncated=truncated, query={"url": url},
                           note=f"{len(pushes)} comments; returned first {len(replies)}" if truncated else None)
