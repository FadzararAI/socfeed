"""Shared sort / posted-window filters for discovery (search & hashtag)."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Literal

PostedWindow = Literal["all", "day", "week", "month", "quarter", "halfyear"]
DiscoverSort = Literal["relevant", "likes", "newest"]

POSTED_CHOICES = ("all", "day", "week", "month", "quarter", "halfyear")
SORT_CHOICES = ("relevant", "likes", "newest")

# TikTok web search ``publish_time`` values.
_POSTED_TO_PUBLISH_TIME: dict[str, str] = {
    "all": "0",
    "day": "1",
    "week": "7",
    "month": "30",
    "quarter": "90",
    "halfyear": "180",
}

# TikTok web search ``sort_type`` values.
_SORT_TO_SORT_TYPE: dict[str, str] = {
    "relevant": "0",
    "likes": "1",
    "newest": "2",
}

_POSTED_SECONDS: dict[str, int | None] = {
    "all": None,
    "day": 24 * 3600,
    "week": 7 * 24 * 3600,
    "month": 30 * 24 * 3600,
    "quarter": 90 * 24 * 3600,
    "halfyear": 180 * 24 * 3600,
}


def normalize_posted(value: str | None) -> PostedWindow:
    if not value:
        return "all"
    v = str(value).strip().lower().replace("_", "").replace("-", "")
    aliases = {
        "all": "all",
        "any": "all",
        "0": "all",
        "day": "day",
        "24h": "day",
        "24hour": "day",
        "24hours": "day",
        "today": "day",
        "1": "day",
        "week": "week",
        "7": "week",
        "7d": "week",
        "month": "month",
        "30": "month",
        "30d": "month",
        "quarter": "quarter",
        "3month": "quarter",
        "3months": "quarter",
        "90": "quarter",
        "halfyear": "halfyear",
        "6month": "halfyear",
        "6months": "halfyear",
        "180": "halfyear",
    }
    out = aliases.get(v, v)
    if out not in POSTED_CHOICES:
        return "all"
    return out  # type: ignore[return-value]


def normalize_discover_sort(value: str | None) -> DiscoverSort:
    if not value:
        return "relevant"
    v = str(value).strip().lower()
    aliases = {
        "relevant": "relevant",
        "relevance": "relevant",
        "ranked": "relevant",
        "0": "relevant",
        "likes": "likes",
        "top": "likes",
        "best": "likes",
        "1": "likes",
        "newest": "newest",
        "new": "newest",
        "latest": "newest",
        "recent": "newest",
        "date": "newest",
        "2": "newest",
    }
    out = aliases.get(v, v)
    if out not in SORT_CHOICES:
        return "relevant"
    return out  # type: ignore[return-value]


def tiktok_publish_time(posted: PostedWindow | str | None) -> str:
    return _POSTED_TO_PUBLISH_TIME[normalize_posted(posted)]


def tiktok_sort_type(sort: DiscoverSort | str | None) -> str:
    return _SORT_TO_SORT_TYPE[normalize_discover_sort(sort)]


def _ts(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text.isdigit():
        return float(text)
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return 0.0


def _likes(post: dict[str, Any]) -> float:
    try:
        return float(post.get("likes") or 0)
    except (TypeError, ValueError):
        return 0.0


def filter_posts_by_posted(
    posts: list[dict[str, Any]],
    posted: PostedWindow | str | None,
    *,
    now: float | None = None,
) -> list[dict[str, Any]]:
    posted = normalize_posted(posted)
    window = _POSTED_SECONDS[posted]
    if window is None:
        return posts
    now = time.time() if now is None else now
    cutoff = now - window
    return [p for p in posts if _ts(p.get("post_date") or p.get("created_at")) >= cutoff]


def sort_posts(posts: list[dict[str, Any]], sort: DiscoverSort | str | None) -> list[dict[str, Any]]:
    sort = normalize_discover_sort(sort)
    rows = list(posts)
    if sort == "likes":
        rows.sort(key=lambda p: (_likes(p), _ts(p.get("post_date"))), reverse=True)
    elif sort == "newest":
        rows.sort(key=lambda p: _ts(p.get("post_date")), reverse=True)
    # relevant: keep fetch order
    return rows
