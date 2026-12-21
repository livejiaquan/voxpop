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


def _print(obj, md: bool):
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

    sub.add_parser("sources", help="list sources and what they need")
    sub.add_parser("doctor", help="check which sources work right now")

    s = sub.add_parser("search", help="search one source")
    s.add_argument("source")
    s.add_argument("query")
    s.add_argument("-n", "--limit", type=int, default=10)
    s.add_argument("--sort", default="top", choices=["top", "recent"])
    s.add_argument("--board", help="PTT board, e.g. Gossiping")

    f = sub.add_parser("feed", help="latest posts from a board / feed / tag / user")
    f.add_argument("source")
    f.add_argument("target", nargs="?", default="")
    f.add_argument("-n", "--limit", type=int, default=20)

    t = sub.add_parser("thread", help="read a post and its comments from a link")
    t.add_argument("ref")
    t.add_argument("--source")
    t.add_argument("-n", "--max-comments", type=int, default=200)

    d = sub.add_parser("digest", help="search several sources at once")
    d.add_argument("query")
    d.add_argument("--sources", help="comma-separated, default: all ready sources")
    d.add_argument("-n", "--per-source", type=int, default=5)
    d.add_argument("--board", help="PTT board to include")

    a = p.parse_args(argv)
    if a.cmd == "sources":
        _print(core.sources(), a.md)
    elif a.cmd == "doctor":
        _print(core.doctor(), a.md)
    elif a.cmd == "search":
        _print(core.search(a.source, a.query, limit=a.limit, sort=a.sort, board=a.board), a.md)
    elif a.cmd == "feed":
        _print(core.feed(a.source, a.target, limit=a.limit), a.md)
    elif a.cmd == "thread":
        _print(core.thread(a.ref, source=a.source, max_comments=a.max_comments), a.md)
    elif a.cmd == "digest":
        srcs = a.sources.split(",") if a.sources else None
        _print(core.digest(a.query, srcs, per_source=a.per_source, ptt_board=a.board), a.md)


if __name__ == "__main__":
    main()
