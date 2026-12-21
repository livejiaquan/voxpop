from voxpop import core
from voxpop.models import Status


def bsky_post(uri, handle, text, likes=0, replies=0):
    return {"uri": uri, "author": {"handle": handle}, "record": {"text": text, "createdAt": "2026-12-21T00:00:00Z"},
            "likeCount": likes, "replyCount": replies}


def test_bluesky_thread_tree(reg, router):
    router.add("getPostThread", {"thread": {
        "post": bsky_post("at://did:a/app.bsky.feed.post/r1", "a.bsky.social", "root", 5, 2),
        "replies": [
            {"post": bsky_post("at://did:b/app.bsky.feed.post/r2", "b.bsky.social", "reply"), "replies": [
                {"post": bsky_post("at://did:a/app.bsky.feed.post/r3", "a.bsky.social", "reply2")}]},
            {"$type": "app.bsky.feed.defs#blockedPost", "uri": "at://x"}]}})
    res = core.thread("https://bsky.app/profile/a.bsky.social/post/r1")
    assert res.status == Status.OK
    root = res.items[0]
    assert root.url == "https://bsky.app/profile/a.bsky.social/post/r1"
    assert len(root.replies) == 1 and root.replies[0].replies[0].text == "reply2"


def test_bluesky_403_without_credentials_says_so(reg, router):
    router.add("searchPosts", "Forbidden", status=403)
    res = core.search("bluesky", "x")
    assert res.status == Status.NEEDS_CREDENTIALS and "BLUESKY_APP_PASSWORD" in res.note


def test_mastodon_thread_builds_tree(reg, router):
    router.add("/statuses/9/context", {"descendants": [
        {"id": "10", "in_reply_to_id": "9", "content": "<p>a</p>", "account": {"acct": "x"}},
        {"id": "11", "in_reply_to_id": "10", "content": "<p>b</p>", "account": {"acct": "y"}},
        {"id": "12", "in_reply_to_id": "99", "content": "<p>orphan</p>", "account": {"acct": "z"}}]})
    router.add("/statuses/9", {"id": "9", "content": "<p>root <br>line</p>", "account": {"acct": "me"},
                               "url": "https://mastodon.social/@me/9"})
    res = core.thread("https://mastodon.social/@me/9")
    root = res.items[0]
    assert root.text == "root \nline" or root.text.startswith("root")
    assert root.replies[0].text == "a" and root.replies[0].replies[0].text == "b"


def test_mastodon_fulltext_without_token_is_honest(reg, router):
    router.add("/api/v2/search", {"statuses": [], "accounts": [], "hashtags": []})
    res = core.search("mastodon", "two words")
    assert res.status == Status.NEEDS_CREDENTIALS


def test_mastodon_hashtag(reg, router):
    router.add("/timelines/tag/python", [{"id": "1", "content": "<p>hi</p>", "account": {"acct": "x"}}])
    res = core.search("mastodon", "#python")
    assert res.status == Status.OK and res.items[0].text == "hi"


def test_official_api_sources_ask_for_keys(reg):
    assert core.search("youtube", "x").status == Status.NEEDS_CREDENTIALS
    t = core.search("threads", "x")
    assert t.status == Status.NEEDS_CREDENTIALS and "threads_keyword_search" in t.note


def test_threads_conversation_tree(reg, router, monkeypatch):
    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "t")
    router.add("/123/conversation", {"data": [
        {"id": "124", "text": "r1", "username": "b", "replied_to": {"id": "123"}},
        {"id": "125", "text": "r2", "username": "a", "replied_to": {"id": "124"}}]})
    router.add("/123?", {"id": "123", "text": "root", "username": "a", "permalink": "https://www.threads.com/@a/post/x"})
    res = core.thread("threads:123", source="threads")
    assert res.status == Status.OK and res.items[0].replies[0].replies[0].text == "r2"


def test_unknown_url(reg):
    assert core.thread("https://example.com/x").status == Status.UNSUPPORTED


def test_digest_skips_unready_and_reports(reg, router):
    router.add("hn.algolia.com", {"hits": [{"objectID": "1", "title": "t", "created_at_i": 1}]})
    router.add("searchPosts", "Forbidden", status=403)
    router.add("/timelines/tag/", [])
    out = core.digest("mcp", per_source=3)
    by = {s["source"]: s["status"] for s in out["summary"]}
    assert by["hn"] == "ok" and by["bluesky"] == "needs_credentials"
    assert by["youtube"] == "needs_credentials" and by["ptt"] == "unsupported"
    assert "dcard" not in by  # experimental sources are opt-in
