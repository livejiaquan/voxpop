from voxpop import core
from voxpop.models import Status

SEARCH = {"hits": [{"objectID": "1", "title": "Show HN: X", "author": "a", "points": 10,
                    "num_comments": 2, "created_at_i": 1766300000, "url": "https://x.dev"}]}
ITEM = {"id": 1, "type": "story", "author": "a", "title": "Show HN: X", "points": 10, "created_at_i": 1766300000,
        "url": "https://x.dev", "children": [
            {"id": 2, "type": "comment", "author": "b", "text": "<p>Nice &amp; fast</p><p>second</p>",
             "created_at_i": 1766300100, "children": [
                 {"id": 3, "type": "comment", "author": "a", "text": "thanks", "children": []}]},
            {"id": 4, "type": "comment", "author": None, "text": None, "children": []}]}


def test_search(reg, router):
    router.add("/search", SEARCH)
    res = core.search("hn", "x", limit=5)
    assert res.status == Status.OK
    it = res.items[0]
    assert it.url == "https://news.ycombinator.com/item?id=1" and it.extra["link"] == "https://x.dev"
    assert it.reply_count == 2 and it.created_at.startswith("2025-12-21")


def test_thread_tree_and_deleted_skipped(reg, router):
    router.add("/items/1", ITEM)
    res = core.thread("https://news.ycombinator.com/item?id=1")
    assert res.status == Status.OK
    root = res.items[0]
    assert [c.author for c in root.replies] == ["b"]
    assert "Nice & fast" in root.replies[0].text and "second" in root.replies[0].text
    assert root.replies[0].replies[0].text == "thanks"


def test_thread_truncates(reg, router):
    router.add("/items/1", ITEM)
    res = core.thread("hn:1", source="hn", max_comments=1)
    assert res.status == Status.PARTIAL and res.truncated


def test_empty_search(reg, router):
    router.add("/search", {"hits": []})
    assert core.search("hn", "nothing").status == Status.EMPTY
