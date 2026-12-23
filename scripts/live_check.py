"""Run by GitHub Actions once a day: one small real request per source, results written to
STATUS.md and status.json so anyone can see which sources work today."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from voxpop import core

ROOT = Path(__file__).resolve().parents[1]


def main():
    checks = core.doctor()
    # one comment-thread read per keyless source, using whatever the feed returned
    for src, target in (("hn", "front"), ("ptt", "Soft_Job"), ("lemmy", ""), ("v2ex", "hot"), ("bluesky", "bsky.app"), ("dcard", "talk")):
        r = core.feed(src, target, limit=1)
        if r.items and r.items[0].url:
            t = core.thread(r.items[0].url, source=src, max_comments=20)
            checks.append({"source": src, "check": "thread", "status": t.status.value, "ok": t.status.usable,
                           "count": t.items[0].count() - 1 if t.items else 0,
                           **({"note": t.note} if t.note else {})})
    for src, action, target in (("lemmy", "feed", ""), ("v2ex", "search", "python"), ("bluesky", "feed", "bsky.app")):
        r = core.feed(src, target, limit=3) if action == "feed" else core.search(src, target, limit=3)
        checks.append({"source": src, "check": action, "status": r.status.value, "ok": r.status.usable,
                       "count": len(r.items), **({"note": r.note} if r.note else {})})
    # raw diagnostics for sources that came back blocked: status, server, page title (no post content)
    import re
    from voxpop.http import default_fetcher
    diag = {}
    for name, url in (("ptt", "https://www.ptt.cc/bbs/Soft_Job/index.html"), ("dcard", "https://www.dcard.tw/f/talk")):
        try:
            r = default_fetcher().get(url, headers={"Cookie": "over18=1"} if name == "ptt" else None)
            title = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
            diag[name] = {"http": r.status_code, "final_url": r.url, "server": r.headers.get("server"),
                          "cf_ray": bool(r.headers.get("cf-ray")), "cf_mitigated": r.headers.get("cf-mitigated"),
                          "title": title.group(1).strip()[:120] if title else None, "length": len(r.text),
                          "has_r_ent": "r-ent" in r.text}
        except Exception as e:  # noqa: BLE001
            diag[name] = {"error": f"{type(e).__name__}: {e}"}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    (ROOT / "status.json").write_text(json.dumps({"checked_at": now, "checks": checks, "diagnostics": diag}, ensure_ascii=False, indent=2) + "\n")
    rows = ["| Source | Check | Result | Note |", "| --- | --- | --- | --- |"]
    for c in checks:
        mark = "✅" if c.get("ok") else ("🔑" if c["status"] == "needs_credentials" else "❌")
        rows.append(f"| {c['source']} | {c.get('check', 'search/feed')} | {mark} {c['status']} | {c.get('note', '')} |")
    (ROOT / "STATUS.md").write_text(
        f"# Source status\n\nChecked from GitHub Actions at {now}. "
        "🔑 means the source needs your own official API key and was not tested here.\n\n" + "\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
