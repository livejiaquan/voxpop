"""The functions both the CLI and the MCP server call."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from .http import Fetcher
from .models import Result, Status
from .sources import registry, source_for_url

_reg = None


def reg(fetcher: Fetcher | None = None):
    global _reg
    if _reg is None or fetcher is not None:
        _reg = registry(fetcher)
    return _reg


def _src(name: str):
    s = reg().get(name)
    if not s:
        raise ValueError(f"unknown source '{name}'. Known: {', '.join(reg())}")
    return s


def sources() -> list[dict]:
    return [s.info() for s in reg().values()]


def search(source: str, query: str, limit: int = 10, sort: str = "top", **opts) -> Result:
    return _src(source).search(query, limit=limit, sort=sort, **opts)


def feed(source: str, target: str = "", limit: int = 20) -> Result:
    return _src(source).feed(target, limit=limit)


def thread(ref: str, source: str | None = None, max_comments: int = 200) -> Result:
    s = _src(source) if source else source_for_url(ref, reg())
    if not s:
        return Result(source=source or "?", action="thread", status=Status.UNSUPPORTED,
                      note="could not tell which platform this link is from; pass source=")
    return s.thread(ref, max_comments=max_comments)


def digest(query: str, sources_: list[str] | None = None, per_source: int = 5,
           ptt_board: str | None = None, sort: str = "top") -> dict:
    """Search several sources at once. Skips sources that cannot run without setup and says so."""
    names = sources_ or [n for n, s in reg().items() if not s.experimental]
    jobs, skipped = {}, []
    for n in names:
        s = _src(n)
        if s.requires_env and s.missing_credentials():
            skipped.append({"source": n, "status": Status.NEEDS_CREDENTIALS.value,
                            "note": f"needs {', '.join(s.missing_credentials())}"})
            continue
        if n == "ptt" and not ptt_board:
            skipped.append({"source": n, "status": Status.UNSUPPORTED.value, "note": "pass ptt_board to include PTT"})
            continue
        jobs[n] = s
    with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as ex:
        futs = {n: ex.submit(s.search, query, limit=per_source, sort=sort, board=ptt_board) for n, s in jobs.items()}
        results = {n: f.result() for n, f in futs.items()}
    return {
        "query": query,
        "summary": [{"source": n, "status": r.status.value, "count": len(r.items), **({"note": r.note} if r.note else {})}
                    for n, r in results.items()] + skipped,
        "results": [r.to_dict(max_text=400) for r in results.values() if r.items],
    }


def doctor() -> list[dict]:
    """Make one small live request per ready source and report what works right now."""
    probes = {
        "hn": lambda s: s.feed("front", limit=3),
        "ptt": lambda s: s.feed("Soft_Job", limit=3),
        "bluesky": lambda s: s.search("news", limit=3),
        "mastodon": lambda s: s.search("#news", limit=3),
        "youtube": lambda s: s.search("news", limit=1),
        "threads": lambda s: s.search("news", limit=3),
        "dcard": lambda s: s.feed("talk", limit=3),
    }
    out = []
    for n, s in reg().items():
        if s.requires_env and s.missing_credentials():
            out.append({"source": n, "status": Status.NEEDS_CREDENTIALS.value, "ok": False,
                        "note": f"needs {', '.join(s.missing_credentials())}"})
            continue
        r = probes[n](s)
        out.append({"source": n, "status": r.status.value, "ok": r.status.usable, "count": len(r.items),
                    **({"note": r.note} if r.note else {})})
    return out
