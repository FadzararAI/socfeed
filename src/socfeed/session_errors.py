"""Session / login-wall errors for optional IG + FB auth cookies."""

from __future__ import annotations


class SessionError(RuntimeError):
    """Base class for social login-session problems."""

    platform: str = "unknown"

    def __init__(self, message: str, *, platform: str | None = None) -> None:
        if platform:
            self.platform = platform
        super().__init__(message)


class SessionExpiredError(SessionError):
    """Configured login session is dead/challenged — renew cookies in ``.env``."""

    def __init__(
        self,
        platform: str,
        detail: str | None = None,
        *,
        renew_hint: str | None = None,
    ) -> None:
        hint = renew_hint or _default_renew_hint(platform)
        extra = f" ({detail})" if detail else ""
        super().__init__(
            f"{platform} login session expired or was invalidated{extra}. {hint}",
            platform=platform,
        )
        self.detail = detail
        self.renew_hint = hint


class SessionRateLimitedError(SessionError):
    """Temporary rate limit / challenge cooldown — retry later."""

    def __init__(self, platform: str, detail: str | None = None) -> None:
        extra = f" ({detail})" if detail else ""
        super().__init__(
            f"{platform} rate-limited or asked to wait{extra}. Retry in a few minutes.",
            platform=platform,
        )
        self.detail = detail


class EnhancedMetricsUnavailable(SessionError):
    """No session configured; enhanced metrics path cannot run."""

    def __init__(self, platform: str, detail: str | None = None) -> None:
        extra = f": {detail}" if detail else ""
        super().__init__(
            f"{platform} session not configured; enhanced metrics unavailable{extra}",
            platform=platform,
        )
        self.detail = detail


def _default_renew_hint(platform: str) -> str:
    key = platform.strip().lower()
    if key in {"instagram", "ig"}:
        return "Please renew IG_SESSION_ID (and ideally IG_CSRFTOKEN) in .env."
    if key in {"facebook", "fb"}:
        return "Please renew FB_SESSION_ID (xs) and FB_C_USER in .env."
    return "Please renew the platform session cookies in .env."
