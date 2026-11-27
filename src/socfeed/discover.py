"""Cross-platform post discovery: keyword search + hashtags."""

from __future__ import annotations

from typing import Any, Literal

DiscoverMode = Literal["search", "hashtag"]


def discover_posts(
    query: str,
    *,
    platform: str = "tiktok",
    mode: DiscoverMode = "search",
    limit: int = 20,
    sort: str = "relevant",
    posted: str = "all",
    proxy: str | None = None,
    headless: bool = True,
) -> dict[str, Any]:
    """Discover public posts by keyword or hashtag.

    Currently implemented for ``platform=tiktok`` only.
    """
    plat = (platform or "tiktok").strip().lower()
    if plat != "tiktok":
        raise NotImplementedError(
            f"Discovery is not implemented yet for platform={plat!r}. Supported: tiktok."
        )
    from .platforms.tiktok_discover import list_tiktok_discover

    return list_tiktok_discover(
        query,
        mode=mode,
        limit=limit,
        sort=sort,
        posted=posted,
        proxy=proxy,
        headless=headless,
    )


def discover_posts_many(queries: list[str], **kwargs: Any) -> list[dict[str, Any]]:
    plat = (kwargs.get("platform") or "tiktok").strip().lower()
    if plat != "tiktok":
        raise NotImplementedError(
            f"Discovery is not implemented yet for platform={plat!r}. Supported: tiktok."
        )
    from .platforms.tiktok_discover import list_tiktok_discover_many

    return list_tiktok_discover_many(queries, **{k: v for k, v in kwargs.items() if k != "platform"})
