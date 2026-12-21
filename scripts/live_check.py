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
    for src, target in (("hn", "front"), ("ptt", "Soft_Job"), ("dcard", "talk")):
        r = core.feed(src, target, limit=1)
        if r.items and r.items[0].url:
            t = core.thread(r.items[0].url, source=src, max_comments=20)
            checks.append({"source": src, "check": "thread", "status": t.status.value, "ok": t.status.usable,
                           "count": t.items[0].count() - 1 if t.items else 0,
                           **({"note": t.note} if t.note else {})})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    (ROOT / "status.json").write_text(json.dumps({"checked_at": now, "checks": checks}, ensure_ascii=False, indent=2) + "\n")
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
