"""Facebook session helpers (alt account / login-wall bypass).

Reads from environment (optionally via a local ``.env`` file):

- ``FB_SESSION_ID`` — Facebook ``xs`` cookie (session token)
- ``FB_C_USER`` — Facebook ``c_user`` cookie (account id); strongly recommended
- ``FB_DATR`` / ``FB_FR`` — optional browser cookies
- ``FB_COOKIES`` — optional raw ``name=value; name2=value2`` header (overrides pieces)
- ``FB_COOKIEFILE`` — optional Netscape cookies.txt (overrides session vars if set)
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any, Literal

from socfeed.session_errors import SessionExpiredError, SessionRateLimitedError

logger = logging.getLogger(__name__)

_SESSION_VERIFY: Literal["unknown", "ok", "expired"] = "unknown"


def _load_env() -> None:
    # Reuse IG loader — same .env candidate paths for both packages.
    from socfeed.ig_auth import load_ig_env

    load_ig_env()


def _cookies_from_netscape(path: Path, *, domain_hint: str = "facebook.com") -> dict[str, str]:
    cookies: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 7:
            continue
        domain, _flag, _path, _secure, _exp, name, value = parts[:7]
        if domain_hint not in domain.lower():
            continue
        cookies[name] = value
    return cookies


def _cookies_from_header(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in raw.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, _, value = part.partition("=")
        name = name.strip()
        value = value.strip()
        if name and value:
            out[name] = value
    return out


def facebook_cookies() -> dict[str, str]:
    """Return cookie dict for Facebook requests, or empty if unset."""
    _load_env()
    cookiefile = (os.environ.get("FB_COOKIEFILE") or "").strip()
    if cookiefile:
        path = Path(cookiefile).expanduser()
        if path.is_file():
            cookies = _cookies_from_netscape(path)
            if cookies:
                logger.debug("FB cookies from file (%s keys)", len(cookies))
                return cookies
            logger.warning("FB_COOKIEFILE has no facebook.com cookies: %s", path)
        else:
            logger.warning("FB_COOKIEFILE not found: %s", path)

    header = (os.environ.get("FB_COOKIES") or "").strip()
    if header:
        cookies = _cookies_from_header(header)
        if cookies:
            logger.debug("FB cookies from FB_COOKIES (%s keys)", len(cookies))
            return cookies

    xs = (os.environ.get("FB_SESSION_ID") or os.environ.get("FB_XS") or "").strip()
    if not xs:
        return {}

    cookies: dict[str, str] = {"xs": xs}

    c_user = (os.environ.get("FB_C_USER") or "").strip()
    if c_user:
        cookies["c_user"] = c_user
    datr = (os.environ.get("FB_DATR") or "").strip()
    if datr:
        cookies["datr"] = datr
    fr = (os.environ.get("FB_FR") or "").strip()
    if fr:
        cookies["fr"] = fr

    logger.debug("FB cookies from FB_SESSION_ID (c_user=%s)", bool(c_user))
    return cookies


def facebook_user_id() -> str:
    """``c_user`` for GraphQL ``__user``, or ``0`` when logged out."""
    cookies = facebook_cookies()
    return str(cookies.get("c_user") or "0")


def facebook_session_configured() -> bool:
    return bool(facebook_cookies())


def classify_facebook_auth_response(
    status_code: int | None,
    body: str | None,
    *,
    html: bool = False,
) -> Literal["ok", "expired", "rate_limited", "unknown"]:
    text = body or ""
    lower = text.lower()
    if status_code == 429 or "too many requests" in lower or "rate limit" in lower:
        return "rate_limited"
    if status_code in {401, 403}:
        return "expired"

    # Prefer USER_ID when present — logged-in pages still mention /login/ in JS.
    user_id = None
    m = re.search(r'"USER_ID"\s*:\s*"(\d+)"', text)
    if m:
        user_id = m.group(1)
        if user_id != "0":
            return "ok"
        if facebook_session_configured():
            return "expired"

    hard_expired = (
        "you must log in to continue",
        'id="loginform"',
        "login_form",
        "checkpoint/block",
    )
    if any(m in lower for m in hard_expired):
        return "expired"
    if html and facebook_session_configured() and user_id == "0":
        return "expired"
    return "ok" if status_code == 200 else "unknown"


def raise_for_facebook_auth_failure(
    status_code: int | None,
    body: str | None,
    *,
    html: bool = False,
    configured: bool | None = None,
) -> None:
    if configured is None:
        configured = facebook_session_configured()
    if not configured:
        return
    kind = classify_facebook_auth_response(status_code, body, html=html)
    detail = (body or "")[:180].replace("\n", " ")
    if kind == "rate_limited":
        raise SessionRateLimitedError("facebook", detail or f"HTTP {status_code}")
    if kind == "expired":
        global _SESSION_VERIFY
        _SESSION_VERIFY = "expired"
        raise SessionExpiredError("facebook", detail or f"HTTP {status_code}")


def verify_facebook_session(*, force: bool = False) -> bool:
    """Validate configured FB session. False if unset; raises if expired."""
    global _SESSION_VERIFY
    if not facebook_session_configured():
        _SESSION_VERIFY = "unknown"
        return False
    if _SESSION_VERIFY == "ok" and not force:
        return True
    if _SESSION_VERIFY == "expired" and not force:
        raise SessionExpiredError(
            "facebook",
            "previously detected as expired in this process",
        )

    from socfeed.vendor.facebook_posts_details.http import fetch_html

    html = fetch_html("https://www.facebook.com/")
    if html is None:
        _SESSION_VERIFY = "expired"
        raise SessionExpiredError("facebook", "homepage fetch failed with session cookies")
    kind = classify_facebook_auth_response(200, html, html=True)
    if kind == "rate_limited":
        raise SessionRateLimitedError("facebook", "homepage rate-limited")
    if kind == "expired":
        _SESSION_VERIFY = "expired"
        raise SessionExpiredError("facebook", "homepage looks logged-out; renew FB_SESSION_ID/FB_C_USER")
    m = re.search(r'"USER_ID"\s*:\s*"(\d+)"', html)
    if not m or m.group(1) == "0":
        _SESSION_VERIFY = "expired"
        raise SessionExpiredError("facebook", "USER_ID missing or 0 while cookies were set")
    _SESSION_VERIFY = "ok"
    logger.info("Facebook session verified OK (USER_ID present)")
    return True


def apply_facebook_cookies(session: Any) -> bool:
    """Attach Facebook cookies to a tls_client / requests session."""
    cookies = facebook_cookies()
    if not cookies:
        return False
    for name, value in cookies.items():
        set_ok = False
        try:
            session.cookies.set(name, value)
            set_ok = True
        except Exception:  # noqa: BLE001
            pass
        if not set_ok:
            try:
                session.cookies[name] = value
                set_ok = True
            except Exception:  # noqa: BLE001
                pass
        if not set_ok:
            try:
                session.cookies.set(name, value, domain=".facebook.com")
            except Exception:  # noqa: BLE001
                logger.debug("could not set FB cookie %s", name)
    return True


def facebook_cookie_header() -> str | None:
    cookies = facebook_cookies()
    if not cookies:
        return None
    return "; ".join(f"{k}={v}" for k, v in cookies.items())


def facebook_cookiefile_for_ytdlp() -> str | None:
    """Netscape cookiefile path for yt-dlp, or None."""
    _load_env()
    configured = (os.environ.get("FB_COOKIEFILE") or "").strip()
    if configured:
        path = Path(configured).expanduser()
        return str(path) if path.is_file() else None

    cookies = facebook_cookies()
    if "xs" not in cookies:
        return None

    import tempfile

    lines = [
        "# Netscape HTTP Cookie File",
        "# Generated from FB_SESSION_ID — do not commit",
    ]
    for name, value in cookies.items():
        lines.append(f".facebook.com\tTRUE\t/\tTRUE\t2147483647\t{name}\t{value}")
    fd, name = tempfile.mkstemp(prefix="fb_cookies_", suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except Exception:  # noqa: BLE001
        try:
            os.close(fd)
        except OSError:
            pass
        return None
    return name
