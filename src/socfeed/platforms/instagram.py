"""Instagram profile followers + recent posts from the public profile page."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from curl_cffi import requests as crequests

from socfeed.ig_auth import apply_instagram_cookies, instagram_request_cookies

logger = logging.getLogger(__name__)

_IG_HEADERS = {
    "Accept-Language": "en-US,en;q=0.9",
    "X-IG-App-ID": "936619743392459",
}

_FOLLOWER_KEY_RE = re.compile(
    r'"follower_count"\s*:\s*(\d+)|"followers_count"\s*:\s*(\d+)',
    re.I,
)
_EDGE_FOLLOWED_BY_RE = re.compile(
    r'"edge_followed_by"\s*:\s*\{\s*"count"\s*:\s*(\d+)',
    re.I,
)
_META_DESC_RE = re.compile(
    r'<meta\s+(?:property="og:description"|name="description")\s+content="([^"]+)"',
    re.I,
)
_META_FOLLOWERS_RE = re.compile(
    r"([\d.,]+)\s*([KkMmBb])?\s*Followers",
    re.I,
)
_JSON_SCRIPT_RE = re.compile(
    r'<script type="application/json"[^>]*>(.*?)</script>',
    re.S,
)


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        raw = value.strip().replace(",", "").replace("\xa0", "")
        if not raw:
            return None
        try:
            return int(float(raw)) if "." in raw else int(raw)
        except ValueError:
            return None
    return None


def _parse_compact_count(token: str, suffix: str | None = None) -> int | None:
    """Parse ``15``, ``1,234``, ``2.4``, ``24M``, ``684M`` style counts."""
    raw = token.strip().replace(",", "").replace("\xa0", "")
    if not raw:
        return None
    mult = 1
    suf = (suffix or "").strip().upper()
    if not suf and raw[-1:].upper() in {"K", "M", "B"}:
        suf = raw[-1].upper()
        raw = raw[:-1]
    if suf == "K":
        mult = 1_000
    elif suf == "M":
        mult = 1_000_000
    elif suf == "B":
        mult = 1_000_000_000
    try:
        return int(float(raw) * mult)
    except ValueError:
        return None


def _walk_follower_candidates(data: Any) -> list[tuple[str | None, int]]:
    """Collect (username, follower_count) pairs from nested IG JSON."""
    found: list[tuple[str | None, int]] = []
    stack: list[Any] = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            uname = node.get("username")
            if isinstance(uname, str):
                uname = uname.lstrip("@").lower()
            else:
                uname = None

            for key in ("follower_count", "followers_count", "followerCount"):
                n = _as_int(node.get(key))
                if n is not None:
                    found.append((uname, n))

            efb = node.get("edge_followed_by")
            if isinstance(efb, dict):
                n = _as_int(efb.get("count"))
                if n is not None:
                    found.append((uname, n))

            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return found


def _followers_from_json_scripts(html: str, handle: str) -> int | None:
    handle_l = handle.lower()
    matched: list[int] = []
    any_counts: list[int] = []
    for raw in _JSON_SCRIPT_RE.findall(html):
        if "follower" not in raw.lower() and "followed_by" not in raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        for uname, n in _walk_follower_candidates(data):
            any_counts.append(n)
            if uname == handle_l:
                matched.append(n)
    if matched:
        return matched[0]
    # Single unambiguous count in page JSON (common on slim embeds)
    if len(set(any_counts)) == 1:
        return any_counts[0]
    return None


def _followers_from_regex(html: str) -> int | None:
    for m in _FOLLOWER_KEY_RE.finditer(html):
        n = _as_int(m.group(1) or m.group(2))
        if n is not None:
            return n
    m = _EDGE_FOLLOWED_BY_RE.search(html)
    if m:
        return _as_int(m.group(1))
    return None


def _followers_from_meta(html: str) -> int | None:
    for content in _META_DESC_RE.findall(html):
        m = _META_FOLLOWERS_RE.search(content.replace("&#064;", "@"))
        if not m:
            continue
        n = _parse_compact_count(m.group(1), m.group(2))
        if n is not None:
            return n
    return None


def _login_wall_hint(html: str) -> bool:
    markers = (
        "Log Into Instagram",
        "loginForm",
        '"login_page"',
        "AuthLoginModule",
    )
    return any(m in html for m in markers)


def extract_followers_from_html(
    html: str,
    handle: str,
    *,
    http_status: int | None = None,
) -> tuple[int | None, str]:
    """Return ``(followers, reason)``. ``reason`` is ``ok`` or a miss code."""
    handle = handle.lstrip("@")

    n = _followers_from_json_scripts(html, handle)
    if n is not None:
        return n, "ok_json_script"

    n = _followers_from_regex(html)
    if n is not None:
        return n, "ok_regex"

    n = _followers_from_meta(html)
    if n is not None:
        return n, "ok_meta_description"

    if http_status is not None and http_status != 200:
        return None, f"http_{http_status}"
    if _login_wall_hint(html):
        return None, "login_wall_or_challenge"
    if not html.strip():
        return None, "empty_body"
    return None, "field_not_found"


def _get_profile_html(username: str) -> tuple[str, int, str]:
    handle = username.lstrip("@")
    cookies = instagram_request_cookies()
    resp = crequests.get(
        f"https://www.instagram.com/{handle}/",
        impersonate="chrome",
        timeout=30,
        headers=_IG_HEADERS,
        cookies=cookies,
    )
    return resp.text, resp.status_code, handle


def profile_followers(username: str) -> int | None:
    """Public follower count for an Instagram username, or ``None`` if missing.

    If ``IG_SESSION_ID`` is configured but Instagram shows a login wall, raises
    ``SessionExpiredError`` so callers renew the cookie instead of treating it
    as a quiet miss.
    """
    from socfeed.ig_auth import instagram_session_configured, raise_for_instagram_auth_failure

    html, status, handle = _get_profile_html(username)
    followers, reason = extract_followers_from_html(html, handle, http_status=status)
    if followers is None and reason == "login_wall_or_challenge" and instagram_session_configured():
        raise_for_instagram_auth_failure(status, html, html=True)
    if followers is None:
        logger.warning(
            "instagram profile_followers miss handle=%s http_status=%s reason=%s body_len=%s",
            handle,
            status,
            reason,
            len(html),
        )
    else:
        logger.debug(
            "instagram profile_followers handle=%s count=%s via=%s http_status=%s",
            handle,
            followers,
            reason,
            status,
        )
    return followers


def _caption_text(node: dict[str, Any]) -> str | None:
    cap = node.get("caption")
    if isinstance(cap, dict):
        return cap.get("text")
    if isinstance(cap, str):
        return cap
    return None


def _pk_int(value: Any) -> int:
    if value is None:
        return 0
    try:
        return int(str(value).split("_")[0])
    except (TypeError, ValueError):
        return 0


def _path_for_media(node: dict[str, Any]) -> str:
    """Prefer /p/ for feed posts/carousels; /reel/ for clips."""
    seo = node.get("seo_canonical_url")
    if isinstance(seo, str):
        if "/reel/" in seo or "/reels/" in seo:
            return "reel"
        if "/p/" in seo:
            return "p"
    product = node.get("product_type")
    media_type = node.get("media_type")
    if product in {"clips", "reel", "reels"}:
        return "reel"
    if product == "carousel_container" or media_type in {1, 8}:
        return "p"
    if media_type == 2:
        return "reel"
    return "p"


def _walk_media(data: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            code = node.get("code") or node.get("shortcode")
            if (
                isinstance(code, str)
                and 8 <= len(code) <= 20
                and code != "en_US"
                and ("caption" in node or "media_type" in node or "product_type" in node)
                and (node.get("pk") or node.get("id"))
            ):
                found.append({
                    "code": code,
                    "path": _path_for_media(node),
                    "like_count": node.get("like_count"),
                    "comment_count": node.get("comment_count"),
                    "taken_at": node.get("taken_at") or node.get("taken_at_ts"),
                    "media_type": node.get("media_type"),
                    "product_type": node.get("product_type"),
                    "caption": _caption_text(node),
                    "pk": node.get("pk") or node.get("id"),
                    "user": node.get("user") if isinstance(node.get("user"), dict) else None,
                })
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return found


def list_profile_posts(username: str, *, limit: int = 12) -> dict[str, Any]:
    """Return recent posts embedded on a logged-out Instagram profile page.

    Posts are sorted newest-first by media id (``pk``). The page typically
    embeds ~12 grid items (including older pinned posts).
    """
    handle = username.lstrip("@")
    session = crequests.Session(impersonate="chrome")
    apply_instagram_cookies(session)
    resp = session.get(
        f"https://www.instagram.com/{handle}/",
        timeout=30,
        headers=_IG_HEADERS,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Instagram profile HTTP {resp.status_code}")

    followers, follow_reason = extract_followers_from_html(
        resp.text, handle, http_status=resp.status_code
    )
    if followers is None:
        logger.warning(
            "instagram list_profile_posts followers miss handle=%s http_status=%s reason=%s",
            handle,
            resp.status_code,
            follow_reason,
        )

    blobs = _JSON_SCRIPT_RE.findall(resp.text)
    media: list[dict[str, Any]] = []
    for raw in blobs:
        if '"code"' not in raw and "shortcode" not in raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        media.extend(_walk_media(data))

    # Dedupe by code, keep richest node (prefer one with caption)
    by_code: dict[str, dict[str, Any]] = {}
    for m in media:
        code = m["code"]
        prev = by_code.get(code)
        if prev is None or (m.get("caption") and not prev.get("caption")):
            by_code[code] = m

    ordered = sorted(by_code.values(), key=lambda m: _pk_int(m.get("pk")), reverse=True)

    posts: list[dict[str, Any]] = []
    display_name = None
    for m in ordered[:limit]:
        user = m.get("user") or {}
        if not display_name:
            display_name = user.get("full_name")
        path = m["path"]
        code = m["code"]
        posts.append({
            "platform": "instagram",
            "url": f"https://www.instagram.com/{path}/{code}/",
            "id": code,
            "username": user.get("username") or handle,
            "display_name": user.get("full_name") or display_name,
            "caption": m.get("caption"),
            "likes": m.get("like_count"),
            "comments": m.get("comment_count"),
            "reposts": None,
            "shares": None,
            "bookmarks": None,
            "views": None,
            "post_date": None,
            "media_type": m.get("media_type"),
            "product_type": m.get("product_type"),
            "status": "ok",
        })

    return {
        "platform": "instagram",
        "username": handle,
        "display_name": display_name,
        "followers": followers,
        "followers_source": follow_reason if followers is not None else None,
        "followers_miss_reason": None if followers is not None else follow_reason,
        "profile_url": f"https://www.instagram.com/{handle}/",
        "posts": posts,
        "count": len(posts),
        "source": "instagram_profile_page",
        "note": "Sorted newest-first by media id. Logged-out pages embed ~12 grid items; use enrich=True for likes/comments.",
    }
