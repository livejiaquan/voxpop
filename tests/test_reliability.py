"""Things an agent should never see: stack traces, one sub-thread eating the comment budget,
real pages called 'blocked', and an exit code of 0 when nothing was read."""
from voxpop import cli, core
from voxpop.http import Response, classify
from voxpop.models import Item, Status
from voxpop.tree import build_tree


def test_bfs_keeps_top_level_replies_first():
    tree = {"id": 0, "kids": [
        {"id": 1, "kids": [{"id": 11, "kids": [{"id": 111, "kids": []}]}]},
        {"id": 2, "kids": []}, {"id": 3, "kids": []}]}
    root, truncated = build_tree(tree, lambda n: Item(source="t", id=str(n["id"])), lambda n: n["kids"], 3)
    assert [c.id for c in root.replies] == ["1", "2", "3"] and truncated


def test_long_real_page_mentioning_a_marker_is_not_blocked():
    page = "<html>" + "x" * 20000 + "someone wrote: just a moment... and 請先登入</html>"
    assert classify(Response(200, page, "https://x", {})) is None


def test_unknown_source_is_a_status_not_a_traceback(reg):
    res = core.search("nope", "x")
    assert res.status == Status.UNSUPPORTED and "unknown source" in res.note


def test_non_json_answer_becomes_error(reg, router):
    router.add("/search", "<html>not json</html>")
    assert core.search("hn", "x").status == Status.ERROR


def test_prefixed_id_from_search_opens_thread(reg, router):
    router.add("/items/7", {"id": 7, "type": "story", "title": "t", "children": []})
    assert core.thread("hn:7").status == Status.OK


def test_default_digest_skips_bluesky_without_credentials(reg, router):
    router.add("/search", {"hits": []})
    router.add("/api/v1/timelines/tag", [])
    out = core.digest("x")
    skipped = {s["source"]: s["status"] for s in out["summary"]}
    assert skipped["bluesky"] == "needs_credentials" and "bluesky" not in [r["source"] for r in out["results"]]


def test_cli_exit_code_reflects_result(reg, router, capsys):
    router.add("/search", {"hits": []})
    assert cli.main(["search", "hn", "x"]) == 0  # empty is still a real answer
    assert cli.main(["search", "nope", "x"]) == 2
