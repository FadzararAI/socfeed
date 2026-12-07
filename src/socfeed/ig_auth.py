"""Instagram session helpers (alt account / login-wall bypass).

Reads from environment (optionally via a local ``.env`` file):

- ``IG_SESSION_ID`` — **optional**; enables views/media-info and richer scrapes.
  Without it, public/limited results still work.
- ``IG_CSRFTOKEN`` — optional; improves GraphQL/POSTs
- ``IG_DS_USER_ID`` — optional; parsed from ``sessionid`` when omitted
- ``IG_COOKIEFILE`` — optional Netscape cookies.txt (overrides session id if set)

When a session *is* configured, helpers validate it and raise
``SessionExpiredError`` if Instagram asks for login again (renew ``.env``).
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any, Literal
from urllib.parse import unquote

from socfeed.session_errors import (
    EnhancedMetricsUnavailable,
    SessionExpiredError,
    SessionRateLimitedError,
)

logger = logging.getLogger(__name__)

_ENV_LOADED = False
_SESSION_VERIFY: Literal["unknown", "ok", "expired"] = "unknown"


def _parse_env_file(path: Path) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip("'").strip('"')
        if not key or not val:
            continue
        existing = os.environ.get(key)
        if existing is None or existing.strip() == "":
            os.environ[key] = val


def load_ig_env(*, force: bool = False) -> None:
    """Load ``.env`` from cwd and common parents once."""
    global _ENV_LOADED
    if _ENV_LOADED and not force:
        return
    _ENV_LOADED = True
    seen: set[Path] = set()
    here = Path(__file__).resolve()
    candidates = [
        Path.cwd() / ".env",
        Path.cwd().parent / ".env",
        here.parents[2] / ".env",
        here.parents[3] / ".env",
        here.parents[3] / "socfeed" / ".env",
        here.parents[3] / "socmeta" / ".env",
    ]
    for path in candidates:
        try:
            resolved = path.resolve()
        except OSError:
            continue
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        _parse_env_file(resolved)
        logger.debug("loaded env from %s", resolved)


def _ds_user_id_from_session(session_id: str) -> str | None:
    raw = unquote(session_id.strip())
    m = re.match(r"^(\d+)[:]", raw)
    return m.group(1) if m else None


def _cookies_from_netscape(path: Path) -> dict[str, str]:
    cookies: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 7:
            continue
        domain, _flag, _path, _secure, _exp, name, value = parts[:7]
        if "instagram.com" not in domain.lower():
            continue
        cookies[name] = value
    return cookies


def instagram_cookies() -> dict[str, str]:
    """Return cookie dict for curl_cffi / requests, or empty if unset."""
    load_ig_env()
    cookiefile = (os.environ.get("IG_COOKIEFILE") or "").strip()
    if cookiefile:
        path = Path(cookiefile).expanduser()
        if path.is_file():
            cookies = _cookies_from_netscape(path)
            if cookies:
                logger.debug("IG cookies from file (%s keys)", len(cookies))
                return cookies
            logger.warning("IG_COOKIEFILE has no instagram.com cookies: %s", path)
        else:
            logger.warning("IG_COOKIEFILE not found: %s", path)

    session_id = (os.environ.get("IG_SESSION_ID") or "").strip()
    if not session_id:
        return {}

    cookies: dict[str, str] = {"sessionid": session_id}
    csrf = (os.environ.get("IG_CSRFTOKEN") or "").strip()
    if csrf:
        cookies["csrftoken"] = csrf
    ds = (os.environ.get("IG_DS_USER_ID") or "").strip() or _ds_user_id_from_session(session_id)
    if ds:
        cookies["ds_user_id"] = ds
    logger.debug("IG cookies from IG_SESSION_ID (ds_user_id=%s)", bool(ds))
    return cookies


def instagram_session_configured() -> bool:
    """True when env/cookiefile provides an Instagram session to use."""
    return bool(instagram_cookies())


def classify_instagram_auth_response(
    status_code: int | None,
    body: str | None,
    *,
    html: bool = False,
) -> Literal["ok", "expired", "rate_limited", "unknown"]:
    """Classify an IG response when a session was (or should be) in use."""
    text = body or ""
    lower = text.lower()

    rate_markers = (
        "please wait a few minutes",
        "wait a few minutes",
        "rate limit",
        "too many requests",
        "feedback_required",
    )
    if status_code == 429 or any(m in lower for m in rate_markers):
        # Instagram often returns require_login + wait message together when throttled.
        if "require_login" in lower or status_code in {401, 403}:
            return "rate_limited"
        return "rate_limited"

    expired_markers = (
        "require_login",
        "login_required",
        "checkpoint_required",
        "challenge_required",
        "accounts/login",
        "login_page",
        "authloginmodule",
        "log into instagram",
        "not-logged-in",
    )
    if status_code in {401, 403} or any(m in lower for m in expired_markers):
        return "expired"

    if html:
        if 'id="loginform"' in lower or "login_form" in lower[:8000]:
            return "expired"

    return "ok" if status_code == 200 else "unknown"


def raise_for_instagram_auth_failure(
    status_code: int | None,
    body: str | None,
    *,
    html: bool = False,
    configured: bool | None = None,
) -> None:
    """Raise SessionExpired / RateLimited when a configured IG session looks dead."""
    if configured is None:
        configured = instagram_session_configured()
    if not configured:
        return
    kind = classify_instagram_auth_response(status_code, body, html=html)
    detail = (body or "")[:180].replace("\n", " ")
    if kind == "rate_limited":
        raise SessionRateLimitedError("instagram", detail or f"HTTP {status_code}")
    if kind == "expired":
        global _SESSION_VERIFY
        _SESSION_VERIFY = "expired"
        raise SessionExpiredError("instagram", detail or f"HTTP {status_code}")


def verify_instagram_session(*, force: bool = False) -> bool:
    """Validate configured IG session once per process.

    Returns:
        True if session is present and working.
        False if no session configured (limited public mode).

    Raises:
        SessionExpiredError / SessionRateLimitedError when configured but unusable.
    """
    global _SESSION_VERIFY
    if not instagram_session_configured():
        _SESSION_VERIFY = "unknown"
        return False
    if _SESSION_VERIFY == "ok" and not force:
        return True
    if _SESSION_VERIFY == "expired" and not force:
        raise SessionExpiredError(
            "instagram",
            "previously detected as expired in this process",
        )

    from curl_cffi import requests as crequests

    try:
        resp = crequests.get(
            "https://www.instagram.com/",
            impersonate="chrome",
            timeout=45,
            headers={
                "Accept-Language": "en-US,en;q=0.9",
                "X-IG-App-ID": "936619743392459",
            },
            cookies=instagram_cookies(),
            allow_redirects=True,
        )
    except Exception as exc:  # noqa: BLE001
        # Redirect storms often mean checkpoint / dead session.
        msg = str(exc).lower()
        if "redirect" in msg or "401" in msg or "403" in msg:
            _SESSION_VERIFY = "expired"
            raise SessionExpiredError("instagram", str(exc)[:180]) from exc
        raise

    kind = classify_instagram_auth_response(resp.status_code, resp.text, html=True)
    if kind == "rate_limited":
        raise SessionRateLimitedError("instagram", f"HTTP {resp.status_code}")
    if kind == "expired" or resp.status_code not in {200, 302}:
        # Probe media API lightly: homepage alone can be ambiguous.
        _SESSION_VERIFY = "expired"
        raise SessionExpiredError(
            "instagram",
            f"home HTTP {resp.status_code}; login wall or dead session",
        )

    # Stronger check: media info on a public shortcode-shaped id should not return require_login
    # when session is healthy. Use accounts endpoint-ish via web_profile of self is flaky;
    # treat clean 200 homepage without login markers as ok.
    if "not-logged-in" in (resp.text or "")[:4000]:
        _SESSION_VERIFY = "expired"
        raise SessionExpiredError("instagram", "homepage reports not-logged-in")

    _SESSION_VERIFY = "ok"
    logger.info("Instagram session verified OK")
    return True


def require_instagram_session_for_enhanced() -> None:
    """Ensure a live IG session for enhanced paths, or raise soft/hard errors."""
    if not instagram_session_configured():
        raise EnhancedMetricsUnavailable(
            "instagram",
            "set IG_SESSION_ID for views/media-info; continuing without it yields limited fields",
        )
    verify_instagram_session()


def apply_instagram_cookies(session: Any) -> bool:
    """Attach Instagram cookies to a curl_cffi session. Returns True if any set."""
    cookies = instagram_cookies()
    if not cookies:
        return False
    for name, value in cookies.items():
        try:
            session.cookies.set(name, value, domain=".instagram.com", path="/")
        except Exception:  # noqa: BLE001
            session.cookies.set(name, value)
    return True


def instagram_authed_session() -> Any:
    """curl_cffi session with IG cookies + CSRF warm-up for ``/api/v1/…`` calls."""
    from curl_cffi import requests as crequests

    session = crequests.Session(impersonate="chrome")
    apply_instagram_cookies(session)
    try:
        home = session.get(
            "https://www.instagram.com/",
            timeout=45,
            headers={
                "Accept-Language": "en-US,en;q=0.9",
                "X-IG-App-ID": "936619743392459",
            },
        )
    except Exception:  # noqa: BLE001
        return session

    csrf = None
    m = re.search(r'"csrf_token"\s*:\s*"([^"]+)"', home.text or "")
    if m:
        csrf = m.group(1)
    if not csrf:
        try:
            csrf = session.cookies.get("csrftoken")
        except Exception:  # noqa: BLE001
            csrf = None
    if csrf:
        try:
            session.cookies.set("csrftoken", csrf, domain=".instagram.com", path="/")
        except Exception:  # noqa: BLE001
            pass
        session._socmeta_ig_csrf = csrf  # type: ignore[attr-defined]
    claim = home.headers.get("x-ig-set-www-claim") or home.headers.get("X-Ig-Set-Www-Claim")
    if claim:
        session._socmeta_ig_claim = claim  # type: ignore[attr-defined]
    return session


def instagram_api_headers(session: Any | None = None) -> dict[str, str]:
    """Headers for Instagram web ``/api/v1/`` requests."""
    headers = {
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "X-IG-App-ID": "936619743392459",
        "X-ASBD-ID": "359341",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.instagram.com/",
        "Origin": "https://www.instagram.com",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
    }
    csrf = getattr(session, "_socmeta_ig_csrf", None) if session is not None else None
    if not csrf and session is not None:
        try:
            csrf = session.cookies.get("csrftoken")
        except Exception:  # noqa: BLE001
            csrf = None
    if not csrf:
        csrf = (os.environ.get("IG_CSRFTOKEN") or "").strip() or None
    if csrf:
        headers["X-CSRFToken"] = str(csrf)
    claim = getattr(session, "_socmeta_ig_claim", None) if session is not None else None
    if claim:
        headers["X-IG-WWW-Claim"] = str(claim)
    return headers


def instagram_request_cookies() -> dict[str, str] | None:
    """Cookies kwarg for one-off ``crequests.get(..., cookies=...)``."""
    cookies = instagram_cookies()
    return cookies or None


def instagram_cookiefile_for_ytdlp() -> str | None:
    """Path usable as yt-dlp ``cookiefile`` (Netscape), or None if unset.

    Prefers ``IG_COOKIEFILE``. Otherwise writes a temp file from ``IG_SESSION_ID``.
    """
    load_ig_env()
    configured = (os.environ.get("IG_COOKIEFILE") or "").strip()
    if configured:
        path = Path(configured).expanduser()
        return str(path) if path.is_file() else None

    cookies = instagram_cookies()
    if "sessionid" not in cookies:
        return None

    import tempfile

    lines = [
        "# Netscape HTTP Cookie File",
        "# Generated from IG_SESSION_ID — do not commit",
    ]
    for name, value in cookies.items():
        # domain, flag, path, secure, expiry, name, value
        lines.append(f".instagram.com\tTRUE\t/\tTRUE\t2147483647\t{name}\t{value}")
    fd, name = tempfile.mkstemp(prefix="ig_cookies_", suffix=".txt")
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
