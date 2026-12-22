from voxpop.http import Response, classify
from voxpop.models import Status


def r(code, text="", headers=None):
    return Response(code, text, "https://x", headers or {})


def test_ok_is_none():
    assert classify(r(200, "<html>hello</html>")) is None


def test_cloudflare_challenge_is_blocked_even_with_200():
    st, note = classify(r(200, "<title>Just a moment...</title><script src=/cdn-cgi/challenge-platform/x>"))
    assert st == Status.BLOCKED and "bypass" in note


def test_429_rate_limited_with_retry_after():
    st, note = classify(r(429, "", {"retry-after": "60"}))
    assert st == Status.RATE_LIMITED and "60" in note


def test_403_plain_is_blocked_and_login_wall_is_login_required():
    assert classify(r(403, "forbidden"))[0] == Status.BLOCKED
    assert classify(r(403, "Please log in to continue"))[0] == Status.LOGIN_REQUIRED


def test_404_and_500():
    assert classify(r(404))[0] == Status.NOT_FOUND
    assert classify(r(502))[0] == Status.ERROR


def test_passive_cloudflare_script_on_a_real_page_is_not_a_block():
    page = "<title>看板 Soft_Job 文章列表</title>" + "<div class=r-ent>x</div>" * 400 + \
           "<script src='/cdn-cgi/challenge-platform/scripts/jsd/main.js'></script>"
    assert classify(r(200, page)) is None


def test_challenge_platform_on_error_page_is_a_block():
    assert classify(r(403, "<script src='/cdn-cgi/challenge-platform/h/b'></script>"))[0] == Status.BLOCKED
