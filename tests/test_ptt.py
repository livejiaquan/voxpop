from voxpop import core
from voxpop.models import Status

INDEX = """<html><body><div id="main-container"><div class="btn-group btn-group-paging">
<a class="btn wide" href="/bbs/Soft_Job/index1.html">最舊</a>
<a class="btn wide" href="/bbs/Soft_Job/index6000.html">‹ 上頁</a></div>
<div class="r-list-container">
<div class="r-ent"><div class="nrec"><span class="hl f3">12</span></div>
 <div class="title"><a href="/bbs/Soft_Job/M.1766300000.A.111.html">[請益] 第一篇</a></div>
 <div class="meta"><div class="author">alice</div><div class="date">12/21</div></div></div>
<div class="r-ent"><div class="nrec"></div><div class="title">(本文已被刪除) [bob]</div>
 <div class="meta"><div class="author">-</div></div></div>
<div class="r-ent"><div class="nrec"><span>爆</span></div>
 <div class="title"><a href="/bbs/Soft_Job/M.1766300500.A.222.html">[心得] 第二篇</a></div>
 <div class="meta"><div class="author">carol</div><div class="date">12/21</div></div></div>
<div class="r-list-sep"></div>
<div class="r-ent"><div class="nrec"></div>
 <div class="title"><a href="/bbs/Soft_Job/M.1500000000.A.000.html">[公告] 板規</a></div>
 <div class="meta"><div class="author">admin</div></div></div>
</div></div></body></html>"""

ARTICLE = """<html><body><div id="main-content" class="bbs-screen bbs-content">
<div class="article-metaline"><span class="article-meta-tag">作者</span><span class="article-meta-value">alice (愛麗絲)</span></div>
<div class="article-metaline-right"><span class="article-meta-tag">看板</span><span class="article-meta-value">Soft_Job</span></div>
<div class="article-metaline"><span class="article-meta-tag">標題</span><span class="article-meta-value">[請益] 第一篇</span></div>
<div class="article-metaline"><span class="article-meta-tag">時間</span><span class="article-meta-value">Sun Dec 21 10:00:00 2026</span></div>
內文第一行
內文第二行

--
※ 發信站: 批踢踢實業坊(ptt.cc), 來自: 1.2.3.4 (臺灣)
<div class="push"><span class="hl push-tag">推 </span><span class="f3 hl push-userid">bob</span><span class="f3 push-content">: 同意</span><span class="push-ipdatetime"> 12/21 10:05</span></div>
<div class="push"><span class="f1 hl push-tag">噓 </span><span class="f3 hl push-userid">eve</span><span class="f3 push-content">: 不同意</span><span class="push-ipdatetime"> 12/21 10:06</span></div>
<div class="push"><span class="f1 hl push-tag">→ </span><span class="f3 hl push-userid">bob</span><span class="f3 push-content">: 補充</span><span class="push-ipdatetime"> 12/21 10:07</span></div>
</div></body></html>"""


def test_feed_newest_first_skips_deleted_and_pinned(reg, router):
    router.add("index.html", INDEX)
    res = core.feed("ptt", "Soft_Job", limit=2)
    assert res.status == Status.OK
    assert [i.title for i in res.items] == ["[心得] 第二篇", "[請益] 第一篇"]
    assert res.items[0].score == 100 and res.items[1].score == 12
    assert router.seen[0].headers.get("cookie") == "over18=1"


def test_search_needs_board(reg):
    assert core.search("ptt", "面試").status == Status.UNSUPPORTED


def test_search_with_board(reg, router):
    router.add("/bbs/Soft_Job/search", INDEX)
    res = core.search("ptt", "面試", board="Soft_Job", limit=10)
    assert res.status == Status.OK and len(res.items) == 2
    assert "q=" in str(router.seen[0].url)


def test_thread(reg, router):
    router.add("M.1766300000.A.111", ARTICLE)
    res = core.thread("https://www.ptt.cc/bbs/Soft_Job/M.1766300000.A.111.html")
    assert res.status == Status.OK
    root = res.items[0]
    assert root.title == "[請益] 第一篇" and root.author == "alice (愛麗絲)"
    assert root.created_at == "2026-12-21T02:00:00+00:00"
    assert "內文第一行" in root.text and "發信站" not in root.text and "同意" not in root.text
    assert [(c.author, c.text, c.extra["tag"]) for c in root.replies] == [
        ("bob", "同意", "推"), ("eve", "不同意", "噓"), ("bob", "補充", "→")]
    assert root.score == 0 and root.extra["push"] == 1 and root.extra["boo"] == 1


def test_thread_truncated(reg, router):
    router.add("M.1766300000.A.111", ARTICLE)
    res = core.thread("ptt:Soft_Job/M.1766300000.A.111", source="ptt", max_comments=1)
    assert res.status == Status.PARTIAL and len(res.items[0].replies) == 1 and res.items[0].reply_count == 3


def test_cloudflare_is_blocked_not_content(reg, router):
    router.add("index.html", "<title>Just a moment...</title>", status=403)
    res = core.feed("ptt", "Gossiping")
    assert res.status == Status.BLOCKED and res.items == []
