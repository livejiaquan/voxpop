"""MCP server. Tools return JSON with a `status` on every result; treat anything other than
ok / partial / empty as 'we could not see', never as 'nobody said anything'."""
from __future__ import annotations

from . import core

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

INSTRUCTIONS = (
    "voxpop reads public posts and comments from Hacker News, Lemmy, PTT, V2EX, Mastodon, Bluesky, YouTube, Threads "
    "and Dcard "
    "without logging in. Every result has a status. 'blocked', 'login_required', 'rate_limited', "
    "'needs_credentials' and 'error' mean voxpop could not see the content: say so, do not conclude that "
    "nobody is talking about it. Cite the url of each post you quote. Pick sources by who posts there "
    "(voxpop_sources lists each one's audience): HN and Lemmy for English-speaking engineers, V2EX for "
    "Chinese-speaking developers, PTT (with a board) for Taiwan, and search each in the language its users write."
)

mcp = _Server("voxpop", instructions=INSTRUCTIONS)


@mcp.tool()
def voxpop_sources() -> list[dict]:
    """List the platforms voxpop can read, what each can do, and which need an API key."""
    return core.sources()


@mcp.tool()
def voxpop_search(source: str, query: str, limit: int = 10, sort: str = "top", board: str | None = None) -> dict:
    """Search one platform for public posts.

    source: hn | lemmy | ptt | v2ex | mastodon (no setup); youtube | threads | bluesky (need the user's key);
    dcard (experimental, often blocked).
    sort: top | recent. board: required for ptt (e.g. 'Gossiping', 'Soft_Job', 'Tech_Job', 'Stock').
    Mastodon without a token searches #hashtags only. Each item has a `ref`: pass it to voxpop_thread.
    """
    return core.search(source, query, limit=limit, sort=sort, board=board).to_dict(max_text=800)


@mcp.tool()
def voxpop_thread(url: str, max_comments: int = 100, source: str | None = None) -> dict:
    """Read one post and its comments as a reply tree. url: a post link, or the `ref` of a search/feed
    item (e.g. 'ptt:Gossiping/M.1700000000.A.123', 'hn:4321', 'v2ex:1234567'). Comments are kept
    breadth-first, so top-level replies are never crowded out by one long sub-thread."""
    return core.thread(url, source=source, max_comments=max_comments).to_dict(max_text=1500)


@mcp.tool()
def voxpop_feed(source: str, target: str = "", limit: int = 20) -> dict:
    """Latest posts from a place. target per source: hn 'front'|'new'|'ask'|'show'; lemmy a community
    ('technology') or '' for everything; ptt a board ('Gossiping'); v2ex 'hot'|'latest' or a node ('python');
    mastodon '#tag' or '@user@instance'; bluesky a handle; dcard a forum ('talk')."""
    return core.feed(source, target, limit=limit).to_dict(max_text=500)


@mcp.tool()
def voxpop_digest(query: str, sources: list[str] | None = None, per_source: int = 5,
                  ptt_board: str | None = None) -> dict:
    """Search several platforms at once and get one summary of who could be read and what was found.
    By default: every no-setup source plus keyed ones whose key is set. PTT is only included when you
    give ptt_board (PTT search is per board). Write the query the way people there would write it."""
    return core.digest(query, sources, per_source=per_source, ptt_board=ptt_board)


@mcp.tool()
def voxpop_doctor() -> list[dict]:
    """Check which platforms work right now from this machine (one small request each)."""
    return core.doctor()


def main():
    mcp.run()


if __name__ == "__main__":
    main()
