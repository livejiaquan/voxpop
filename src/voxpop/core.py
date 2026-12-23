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


class UnknownSource(ValueError):
    pass


def _src(name: str):
    s = reg().get((name or "").lower().strip())
    if not s:
        raise UnknownSource(f"unknown source '{name}'. Known: {', '.join(reg())}")
    return s


def _run(source: str, action: str, fn) -> Result:
    """Never let a parsing surprise escape as a stack trace: report it as an error result."""
    try:
        return fn()
    except UnknownSource as e:
        return Result(source=source, action=action, status=Status.UNSUPPORTED, note=str(e))
    except Exception as e:  # noqa: BLE001 - the agent needs a status, not a traceback
        return Result(source=source, action=action, status=Status.ERROR,
                      note=f"voxpop bug or unexpected response: {type(e).__name__}: {e}")


def sources() -> list[dict]:
    return [s.info() for s in reg().values()]


def search(source: str, query: str, limit: int = 10, sort: str = "top", **opts) -> Result:
    return _run(source, "search", lambda: _src(source).search(query, limit=limit, sort=sort, **opts))


def feed(source: str, target: str = "", limit: int = 20) -> Result:
    return _run(source, "feed", lambda: _src(source).feed(target, limit=limit))


def thread(ref: str, source: str | None = None, max_comments: int = 100) -> Result:
    def go():
        if not source and ref.split(":", 1)[0] in reg():
            name, rest = ref.split(":", 1)  # "ptt:Board/M.123.A.456" or "hn:123" from search results
            return _src(name).thread(rest, max_comments=max_comments)
        s = _src(source) if source else source_for_url(ref, reg())
        if not s:
            return Result(source=source or "?", action="thread", status=Status.UNSUPPORTED,
                          note="could not tell which platform this link is from; give the source (MCP: source=, CLI: --source)")
        return s.thread(ref, max_comments=max_comments)
    return _run(source or "?", "thread", go)


def digest(query: str, sources_: list[str] | None = None, per_source: int = 5,
           ptt_board: str | None = None, sort: str = "top") -> dict:
    """Search several sources at once. Skips sources that cannot run without setup and says so."""
    default = not sources_
    names = sources_ or [n for n, s in reg().items() if not s.experimental]
    jobs, skipped = {}, []
    for n in names:
        s = reg().get(n.lower().strip())
        if not s:
            skipped.append({"source": n, "status": Status.UNSUPPORTED.value, "note": "unknown source"})
            continue
        n = s.name
        if default and s.default_search_skip():
            skipped.append({"source": n, "status": Status.NEEDS_CREDENTIALS.value, "note": s.default_search_skip()})
            continue
        if s.requires_env and s.missing_credentials():
            skipped.append({"source": n, "status": Status.NEEDS_CREDENTIALS.value,
                            "note": f"needs {', '.join(s.missing_credentials())}"})
            continue
        if n == "ptt" and not ptt_board:
            skipped.append({"source": n, "status": Status.UNSUPPORTED.value, "note": "pass ptt_board to include PTT"})
            continue
        jobs[n] = s
    with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as ex:
        futs = {n: ex.submit(_run, n, "search", lambda s=s: s.search(query, limit=per_source, sort=sort, board=ptt_board))
                for n, s in jobs.items()}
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
        "bluesky": lambda s: s.feed("bsky.app", limit=3),  # search needs an app password; feeds and threads don't
        "mastodon": lambda s: s.search("#news", limit=3),
        "lemmy": lambda s: s.search("python", limit=3),
        "v2ex": lambda s: s.feed("hot", limit=3),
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
        r = _run(n, "doctor", lambda: probes[n](s))
        note = r.note
        if n == "bluesky" and r.status.usable and s.default_search_skip():
            note = "threads and profiles work; search needs BLUESKY_HANDLE + BLUESKY_APP_PASSWORD"
        out.append({"source": n, "status": r.status.value, "ok": r.status.usable, "count": len(r.items),
                    **({"note": note} if note else {})})
    return out
