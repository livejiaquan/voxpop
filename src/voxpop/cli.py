"""voxpop command line. Prints JSON by default (for agents); --md prints readable text."""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__, core
from .models import Item, Result


def _md_item(it: Item, depth: int = 0, out: list | None = None) -> list:
    out = [] if out is None else out
    pad = "  " * depth
    head = " · ".join(x for x in [it.author, it.created_at, f"score {it.score}" if it.score is not None else None] if x)
    if it.title:
        out.append(f"{pad}## {it.title}")
    out.append(f"{pad}- **{head}**" + (f" <{it.url}>" if it.url and depth == 0 else ""))
    for line in (it.text or "").splitlines()[:40]:
        out.append(f"{pad}  {line}")
    for r in it.replies:
        _md_item(r, depth + 1, out)
    return out


def _md_rows(rows: list[dict]) -> None:
    for r in rows:
        good = r.get("ok") or r.get("ready") or r.get("status") in ("ok", "partial", "empty")
        mark = "ok  " if good else "--  "
        needs = r.get("credentials_missing") if r.get("ready") is False else None
        can = ",".join(r["can"]) if isinstance(r.get("can"), list) else None
        bits = [r.get("source") or r.get("name"), r.get("status") or can,
                f"needs {', '.join(needs)}" if needs else None,
                f"{r['count']} items" if "count" in r else None, r.get("note")]
        print(mark + " · ".join(str(b) for b in bits if b))


def _print(obj, md: bool):
    if md and isinstance(obj, list):
        return _md_rows(obj)
    if md and isinstance(obj, dict) and "summary" in obj:
        print(f"# digest: {obj['query']}")
        read = [r for r in obj["summary"] if r["status"] in ("ok", "partial", "empty")]
        other = [r for r in obj["summary"] if r not in read]
        _md_rows(read)
        if other:  # one line, so the reason each source was skipped is visible without burying the results
            print("--  not read: " + "; ".join(f"{r['source']} ({r['status']})" for r in other))
        for r in obj["results"]:
            print(f"\n[{r['source']}]")
            for it in r["items"]:
                print(f"- {it.get('title') or (it.get('text') or '')[:120]}  <{it.get('url')}>")
        return
    if md and isinstance(obj, Result):
        print(f"[{obj.source} · {obj.action} · {obj.status.value}]" + (f" {obj.note}" if obj.note else ""))
        for it in obj.items:
            print("\n".join(_md_item(it)))
            print()
        return
    if isinstance(obj, Result):
        obj = obj.to_dict()
    json.dump(obj, sys.stdout, ensure_ascii=False, indent=2)
    print()


def main(argv=None):
    p = argparse.ArgumentParser(prog="voxpop", description="Read public conversations, honestly.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--md", action="store_true", help="readable output instead of JSON")
    sub = p.add_subparsers(dest="cmd", required=True)
    md = argparse.ArgumentParser(add_help=False)
    md.add_argument("--md", action="store_true", default=argparse.SUPPRESS, help="readable output instead of JSON")

    sub.add_parser("sources", parents=[md], help="list sources and what they need")
    sub.add_parser("doctor", parents=[md], help="check which sources work right now")

    s = sub.add_parser("search", parents=[md], help="search one source")
    s.add_argument("source")
    s.add_argument("query")
    s.add_argument("-n", "--limit", type=int, default=10)
    s.add_argument("--sort", default="top", choices=["top", "recent"], help="top (default) or recent")
    s.add_argument("--board", help="PTT board, e.g. Gossiping")

    f = sub.add_parser("feed", parents=[md], help="latest posts from a board / feed / tag / user")
    f.add_argument("source")
    f.add_argument("target", nargs="?", default="")
    f.add_argument("-n", "--limit", type=int, default=20)

    t = sub.add_parser("thread", parents=[md], help="read a post and its comments from a link")
    t.add_argument("ref")
    t.add_argument("--source")
    t.add_argument("-n", "--max-comments", type=int, default=200)

    d = sub.add_parser("digest", parents=[md], help="search several sources at once")
    d.add_argument("query")
    d.add_argument("--sources", help="comma-separated, default: all ready sources")
    d.add_argument("-n", "--per-source", type=int, default=5)
    d.add_argument("--board", help="PTT board to include")

    a = p.parse_args(argv)
    if a.cmd == "sources":
        out = core.sources()
    elif a.cmd == "doctor":
        out = core.doctor()
    elif a.cmd == "search":
        out = core.search(a.source, a.query, limit=a.limit, sort=a.sort, board=a.board)
    elif a.cmd == "feed":
        out = core.feed(a.source, a.target, limit=a.limit)
    elif a.cmd == "thread":
        out = core.thread(a.ref, source=a.source, max_comments=a.max_comments)
    else:
        srcs = a.sources.split(",") if a.sources else None
        out = core.digest(a.query, srcs, per_source=a.per_source, ptt_board=a.board)
    try:
        _print(out, a.md)
        sys.stdout.flush()
    except BrokenPipeError:  # `voxpop ... | head` is fine
        sys.stderr.close()
        return 0
    # exit 0 only if we actually saw something, so shell scripts can trust it
    if isinstance(out, Result):
        return 0 if out.status.usable else 2
    if a.cmd == "digest":
        return 0 if out["results"] else 2
    if a.cmd == "doctor":
        return 0 if any(r["ok"] for r in out) else 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
