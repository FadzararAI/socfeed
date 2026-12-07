"""Unit tests for Instagram follower HTML extraction (no network)."""

from __future__ import annotations

from socfeed.platforms.instagram import extract_followers_from_html, _parse_compact_count


def test_parse_compact_count():
    assert _parse_compact_count("15") == 15
    assert _parse_compact_count("1,234") == 1234
    assert _parse_compact_count("2.4", "M") == 2_400_000
    assert _parse_compact_count("684M") == 684_000_000
    assert _parse_compact_count("24", "K") == 24_000


def test_json_script_username_match():
    html = """
    <script type="application/json">
    {"user":{"username":"natgeo","follower_count":267112023,"pk":"1"}}
    </script>
    """
    n, reason = extract_followers_from_html(html, "natgeo", http_status=200)
    assert n == 267112023
    assert reason == "ok_json_script"


def test_regex_follower_count():
    html = '<html>"follower_count":12345</html>'
    n, reason = extract_followers_from_html(html, "someone", http_status=200)
    assert n == 12345
    assert reason == "ok_regex"


def test_meta_description_compact():
    html = (
        '<meta property="og:description" '
        'content="24M Followers, 369 Following, 3,308 Posts - See Instagram photos">'
    )
    n, reason = extract_followers_from_html(html, "creators", http_status=200)
    assert n == 24_000_000
    assert reason == "ok_meta_description"


def test_miss_logs_reason_login_wall():
    html = "<html>Log Into Instagram<form id='loginForm'></form></html>"
    n, reason = extract_followers_from_html(html, "x", http_status=200)
    assert n is None
    assert reason == "login_wall_or_challenge"


def test_miss_http_status():
    n, reason = extract_followers_from_html("<html></html>", "x", http_status=404)
    assert n is None
    assert reason == "http_404"


def test_miss_field_not_found():
    n, reason = extract_followers_from_html(
        "<html><body>public profile shell</body></html>",
        "x",
        http_status=200,
    )
    assert n is None
    assert reason == "field_not_found"
