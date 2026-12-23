"""Start the real MCP server over stdio, the way Claude Code / Cursor do, and list its tools."""
import sys

import anyio
import pytest

mcp = pytest.importorskip("mcp")
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402


def test_server_starts_and_lists_tools():
    async def go():
        with anyio.fail_after(30):
            return await _go()

    async def _go():
        params = StdioServerParameters(command=sys.executable, args=["-m", "voxpop.mcp_server"])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = {t.name for t in (await s.list_tools()).tools}
            res = await s.call_tool("voxpop_sources", {})
            return tools, res
    tools, res = anyio.run(go)
    assert {"voxpop_search", "voxpop_thread", "voxpop_feed", "voxpop_digest", "voxpop_sources",
            "voxpop_doctor"} <= tools
    assert not (getattr(res, "is_error", None) or getattr(res, "isError", None))
