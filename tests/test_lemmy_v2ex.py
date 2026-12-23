from voxpop import core
from voxpop.models import Status

PV = {"post": {"id": 5, "name": "Rust 2025?", "body": "thoughts", "ap_id": "https://lemmy.world/post/5",
               "published": "2026-12-01T00:00:00Z", "url": "https://blog.rust-lang.org"},
      "creator": {"name": "ann"}, "community": {"name": "rust", "actor_id": "https://programming.dev/c/rust"},
      "counts": {"score": 42, "comments": 3}}


def c(cid, path, score, text):
    return {"comment": {"id": cid, "path": path, "content": text, "ap_id": f"https://lemmy.world/comment/{cid}"},
            "creator": {"name": f"u{cid}"}, "counts": {"score": score}}


def test_lemmy_search(reg, router):
    router.add("/api/v3/search", {"posts": [PV]})
    r = core.search("lemmy", "rust")
    assert r.status == Status.OK and r.items[0].title == "Rust 2025?"
    assert r.items[0].extra["community"] == "rust" and r.items[0].extra["instance"] == "programming.dev"


def test_lemmy_thread_tree_from_paths(reg, router):
    router.add("/api/v3/post?", {"post_view": PV})
    router.add("/api/v3/comment/list", {"comments": [c(3, "0.1.3", 9, "deep"), c(1, "0.1", 5, "top"),
                                                     c(2, "0.2", 7, "top2")]})
    r = core.thread("https://lemmy.world/post/5")
    root = r.items[0]
    assert r.status == Status.OK
    assert [x.text for x in root.replies] == ["top2", "top"] and root.replies[1].replies[0].text == "deep"


def test_v2ex_thread_flat_floors(reg, router):
    router.add("/topics/show.json", [{"id": 9, "title": "求推荐", "content": "?", "replies": 2,
                                      "member": {"username": "a"}, "node": {"name": "qna"}, "created": 1766300000}])
    router.add("/replies/show.json", [{"id": 1, "content": "一楼", "member": {"username": "b"}, "created": 1766300100},
                                      {"id": 2, "content": "二楼", "member": {"username": "c"}, "created": 1766300200}])
    r = core.thread("https://www.v2ex.com/t/9#reply2")
    assert r.status == Status.OK
    assert [x.extra["floor"] for x in r.items[0].replies] == [1, 2] and r.items[0].extra["node"] == "qna"


def test_v2ex_unknown_node_is_not_found(reg, router):
    router.add("/topics/show.json", {"status": "error"})
    assert core.feed("v2ex", "nope").status == Status.NOT_FOUND


def test_lemmy_multiword_search_keeps_posts_with_every_word(reg, router):
    other = {**PV, "post": {**PV["post"], "id": 6, "name": "Rust jobs", "body": "hiring"}}
    router.add("/api/v3/search", {"posts": [other, {**PV, "post": {**PV["post"], "body": "rust 2025 pricing"}}]})
    r = core.search("lemmy", "rust pricing")
    assert [i.id for i in r.items] == ["5"]
