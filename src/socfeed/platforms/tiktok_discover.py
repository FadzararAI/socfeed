"""TikTok keyword search + hashtag discovery via Playwright network capture.

TikTok signs ``/api/search/item/full/`` and ``/api/challenge/item_list/`` in the
browser. Direct HTTP from many IPs returns empty bodies (``tt_orcas_res=1``),
so we load the public page and collect the page's own XHR JSON.
"""

from __future__ import annotations

from typing import Any, Literal
from urllib.parse import quote, urlencode

from socfeed.discover_filters import (
    filter_posts_by_posted,
    normalize_discover_sort,
    normalize_posted,
    sort_posts,
    tiktok_publish_time,
    tiktok_sort_type,
)
from socfeed.normalize import _as_int, iso_from_timestamp

DiscoverMode = Literal["search", "hashtag"]


def _require_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "TikTok search/hashtag requires Playwright. Install with: "
            "pip install 'socfeed[search]' && playwright install chromium"
        ) from exc
    return sync_playwright


def _normalize_item(raw: dict[str, Any]) -> dict[str, Any]:
    author = raw.get("author") or {}
    stats = raw.get("stats") or raw.get("statsV2") or {}
    username = author.get("uniqueId") or author.get("unique_id")
    vid = str(raw.get("id") or raw.get("aweme_id") or "")
    url = f"https://www.tiktok.com/@{username}/video/{vid}" if username and vid else None
    likes = _as_int(stats.get("diggCount") or stats.get("digg_count"))
    comments = _as_int(stats.get("commentCount") or stats.get("comment_count"))
    shares = _as_int(stats.get("shareCount") or stats.get("share_count"))
    views = _as_int(stats.get("playCount") or stats.get("play_count"))
    bookmarks = _as_int(stats.get("collectCount") or stats.get("collect_count"))
    return {
        "platform": "tiktok",
        "url": url,
        "id": vid or None,
        "username": username,
        "display_name": author.get("nickname"),
        "caption": raw.get("desc") or raw.get("description"),
        "likes": likes,
        "comments": comments,
        "reposts": None,
        "shares": shares,
        "bookmarks": bookmarks,
        "views": views,
        "post_date": iso_from_timestamp(raw.get("createTime") or raw.get("create_time")),
        "duration": _as_int((raw.get("video") or {}).get("duration")),
        "status": "ok",
    }


def _items_from_payload(data: dict[str, Any]) -> list[dict[str, Any]]:
    batch: list[dict[str, Any]] = []
    if not isinstance(data, dict):
        return batch
    if isinstance(data.get("itemList"), list):
        batch.extend(x for x in data["itemList"] if isinstance(x, dict))
    # search/general shapes
    rows = data.get("data")
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = row.get("item") or row.get("aweme_info") or row.get("itemStruct")
            if isinstance(item, dict):
                batch.append(item)
            elif row.get("id") and (row.get("author") or row.get("desc")):
                batch.append(row)
    return batch


def _build_url(
    *,
    mode: DiscoverMode,
    query: str,
    sort: str,
    posted: str,
) -> str:
    q = query.strip().lstrip("#")
    if mode == "hashtag":
        # Hashtag feed has no stable server-side time/sort query; filter client-side.
        return f"https://www.tiktok.com/tag/{quote(q)}"
    params = {
        "q": q,
        "sort_type": tiktok_sort_type(sort),
        "publish_time": tiktok_publish_time(posted),
    }
    return "https://www.tiktok.com/search/video?" + urlencode(params)


def _capture_items(
    url: str,
    *,
    mode: DiscoverMode,
    limit: int,
    proxy: str | None = None,
    headless: bool = True,
    timeout_ms: int = 60000,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    sync_playwright = _require_playwright()
    markers = (
        ("/api/challenge/item_list",)
        if mode == "hashtag"
        else ("/api/search/item/full", "/api/search/general/full", "/api/search/item/")
    )
    collected: list[dict[str, Any]] = []
    seen: set[str] = set()
    meta: dict[str, Any] = {"requests": 0, "nonempty": 0, "url": url}

    launch_kwargs: dict[str, Any] = {"headless": headless}
    if proxy:
        launch_kwargs["proxy"] = {"server": proxy}

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(
            viewport={"width": 1400, "height": 900},
            locale="en-US",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        def on_response(resp) -> None:
            u = resp.url
            if not any(m in u for m in markers):
                return
            meta["requests"] += 1
            try:
                body = resp.body()
            except Exception:
                body = b""
            if not body:
                return
            try:
                data = resp.json()
            except Exception:
                return
            batch = _items_from_payload(data)
            if not batch:
                return
            meta["nonempty"] += 1
            for raw in batch:
                row = _normalize_item(raw)
                iid = str(row.get("id") or "")
                if not iid or iid in seen:
                    continue
                seen.add(iid)
                collected.append(row)

        page.on("response", on_response)
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(3500)

        # Scroll until we have enough or pages stop yielding.
        stagnant = 0
        for _ in range(max(8, (limit // 8) + 3)):
            before = len(collected)
            if before >= limit:
                break
            page.mouse.wheel(0, 4500)
            page.wait_for_timeout(2200)
            if len(collected) == before:
                stagnant += 1
                if stagnant >= 3:
                    break
            else:
                stagnant = 0

        browser.close()

    return collected, meta


def list_tiktok_discover(
    query: str,
    *,
    mode: DiscoverMode = "search",
    limit: int = 20,
    sort: str = "relevant",
    posted: str = "all",
    proxy: str | None = None,
    headless: bool = True,
) -> dict[str, Any]:
    """List TikTok posts for a keyword search or hashtag."""
    query = (query or "").strip()
    if not query:
        raise ValueError("query is required")
    mode = "hashtag" if mode == "hashtag" else "search"
    sort_n = normalize_discover_sort(sort)
    posted_n = normalize_posted(posted)

    # Over-fetch a bit when client-side posted filter will drop rows (hashtag).
    fetch_limit = limit
    if mode == "hashtag" and posted_n != "all":
        fetch_limit = min(max(limit * 4, limit), 120)

    page_url = _build_url(mode=mode, query=query, sort=sort_n, posted=posted_n)
    raw_posts, meta = _capture_items(
        page_url,
        mode=mode,
        limit=fetch_limit,
        proxy=proxy,
        headless=headless,
    )

    posts = filter_posts_by_posted(raw_posts, posted_n)
    # Search already requested server sort; still normalize / allow likes override.
    posts = sort_posts(posts, sort_n)
    posts = posts[: max(int(limit), 1)]

    tag = query.lstrip("#")
    if mode == "hashtag":
        result_url = f"https://www.tiktok.com/tag/{quote(tag)}"
        note = "TikTok hashtag feed via browser capture."
    else:
        result_url = page_url
        note = "TikTok keyword search via browser capture."

    if meta.get("requests") and not meta.get("nonempty"):
        status = "fail"
        error = (
            "TikTok returned empty listing responses (bot/IP gate). "
            "Try --proxy with a residential exit, or run from a residential network."
        )
        note += " Listing API gated."
    elif not posts:
        status = "fail"
        error = "No posts matched the query/filters."
    else:
        status = "ok"
        error = None

    note += f" sort={sort_n}; posted={posted_n}."

    return {
        "platform": "tiktok",
        "mode": mode,
        "query": tag if mode == "hashtag" else query,
        "url": result_url,
        "sort": sort_n,
        "posted": posted_n,
        "count": len(posts),
        "posts": posts,
        "source": "tiktok-playwright",
        "note": note,
        "status": status,
        "error": error,
        "meta": meta,
    }


def list_tiktok_discover_many(
    queries: list[str],
    **kwargs: Any,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for q in queries:
        try:
            results.append(list_tiktok_discover(q, **kwargs))
        except Exception as exc:  # noqa: BLE001
            results.append(
                {
                    "platform": "tiktok",
                    "mode": kwargs.get("mode", "search"),
                    "query": q,
                    "posts": [],
                    "count": 0,
                    "status": "fail",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
    return results
