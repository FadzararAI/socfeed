from __future__ import annotations

from typing import Any, Literal

import yt_dlp

from socfeed.normalize import normalize_ytdlp, iso_from_timestamp, _as_int
from socfeed.profile_ref import youtube_tab_url
from socfeed.ytdlp_patch import apply as apply_ytdlp_patch

YoutubeContent = Literal["videos", "shorts", "both"]


def extract_via_ytdlp(
    url: str,
    *,
    platform: str,
    cookies_from_browser: str | None = None,
    cookiefile: str | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    apply_ytdlp_patch()

    opts: dict[str, Any] = {
        "quiet": not verbose,
        "no_warnings": not verbose,
        "skip_download": True,
        "ignoreerrors": False,
        "extract_flat": False,
        "ignore_no_formats_error": True,
    }
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    if cookiefile:
        opts["cookiefile"] = cookiefile

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        if info is None:
            raise RuntimeError(f"No metadata returned for {url}")
        if info.get("_type") == "playlist" and info.get("entries"):
            entries = [e for e in info["entries"] if e]
            if len(entries) == 1:
                info = entries[0]
        return normalize_ytdlp(info, url=url, platform=platform)


def _flat_entries(
    url: str,
    *,
    limit: int,
    cookies_from_browser: str | None,
    cookiefile: str | None,
    verbose: bool,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    opts: dict[str, Any] = {
        "quiet": not verbose,
        "no_warnings": not verbose,
        "skip_download": True,
        "extract_flat": "in_playlist",
        "playlistend": limit,
        "ignoreerrors": True,
    }
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    if cookiefile:
        opts["cookiefile"] = cookiefile

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise RuntimeError(f"No playlist data for {url}")
    entries = [e for e in (info.get("entries") or []) if e][:limit]
    return info, entries


def _entry_to_post(
    e: dict[str, Any],
    *,
    platform: str,
    username: str,
    display_name: str | None,
    kind: str | None = None,
) -> dict[str, Any]:
    post_url = e.get("url") or e.get("webpage_url")
    vid = e.get("id") or e.get("display_id")
    if post_url and not str(post_url).startswith("http"):
        if platform == "tiktok":
            post_url = f"https://www.tiktok.com/@{username}/video/{vid}"
        elif platform == "youtube":
            if kind == "short":
                post_url = f"https://www.youtube.com/shorts/{vid}"
            else:
                post_url = f"https://www.youtube.com/watch?v={vid}"
    elif platform == "youtube" and kind == "short" and vid:
        post_url = f"https://www.youtube.com/shorts/{vid}"

    row = {
        "platform": platform,
        "url": post_url,
        "id": vid,
        "username": e.get("uploader") or e.get("channel") or username,
        "display_name": e.get("uploader") or e.get("channel") or display_name,
        "caption": e.get("description") or e.get("title"),
        "likes": _as_int(e.get("like_count")),
        "comments": _as_int(e.get("comment_count")),
        "reposts": None if platform == "tiktok" else _as_int(e.get("repost_count")),
        "shares": _as_int(e.get("repost_count") if platform == "tiktok" else e.get("share_count")),
        "bookmarks": _as_int(e.get("bookmark_count") or e.get("save_count")),
        "views": _as_int(e.get("view_count")),
        "post_date": iso_from_timestamp(e.get("timestamp")) or e.get("upload_date"),
        "duration": e.get("duration"),
        "status": "ok",
    }
    if kind:
        row["kind"] = kind
    return row


def list_via_ytdlp(
    profile_url: str,
    *,
    platform: str,
    username: str,
    limit: int = 20,
    youtube_content: YoutubeContent = "videos",
    cookies_from_browser: str | None = None,
    cookiefile: str | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    """List recent posts/videos from a profile URL using yt-dlp flat playlist mode.

    For YouTube, ``youtube_content`` selects the channel tab(s):
      - ``videos`` (default): ``/videos``
      - ``shorts``: ``/shorts`` only
      - ``both``: ``/videos`` then ``/shorts`` (``limit`` each)
    """
    apply_ytdlp_patch()

    if platform != "youtube":
        info, entries = _flat_entries(
            profile_url,
            limit=limit,
            cookies_from_browser=cookies_from_browser,
            cookiefile=cookiefile,
            verbose=verbose,
        )
        display = info.get("uploader") or info.get("channel") or info.get("title")
        posts = [
            _entry_to_post(e, platform=platform, username=username, display_name=display)
            for e in entries
        ]
        return {
            "platform": platform,
            "username": username,
            "display_name": display,
            "followers": _as_int(info.get("channel_follower_count")),
            "profile_url": profile_url,
            "posts": posts,
            "count": len(posts),
            "source": "yt-dlp",
        }

    content = (youtube_content or "videos").lower()
    if content not in {"videos", "shorts", "both"}:
        content = "videos"

    tabs: list[tuple[str, str]] = []
    if content in {"videos", "both"}:
        tabs.append(("videos", "video"))
    if content in {"shorts", "both"}:
        tabs.append(("shorts", "short"))

    posts: list[dict[str, Any]] = []
    display = None
    followers = None
    primary_url = None
    missing_tabs: list[str] = []
    empty_tabs: list[str] = []
    tab_counts: dict[str, int] = {}

    for tab, kind in tabs:
        tab_url = youtube_tab_url(username, tab)
        if primary_url is None:
            primary_url = tab_url
        try:
            info, entries = _flat_entries(
                tab_url,
                limit=limit,
                cookies_from_browser=cookies_from_browser,
                cookiefile=cookiefile,
                verbose=verbose,
            )
        except RuntimeError:
            missing_tabs.append(tab)
            tab_counts[tab] = 0
            continue

        if display is None:
            display = info.get("uploader") or info.get("channel") or info.get("title")
            # Strip " - Videos"/" - Shorts" suffix from tab titles when present
            if isinstance(display, str):
                for suffix in (" - Videos", " - Shorts", " - Live"):
                    if display.endswith(suffix):
                        display = display[: -len(suffix)]
                        break
        if followers is None:
            followers = _as_int(info.get("channel_follower_count"))
        if not entries:
            empty_tabs.append(tab)
            tab_counts[tab] = 0
            continue
        tab_counts[tab] = len(entries)
        for e in entries:
            posts.append(
                _entry_to_post(
                    e,
                    platform="youtube",
                    username=username,
                    display_name=display,
                    kind=kind,
                )
            )

    # If Shorts-only (or Videos-only) failed, probe the other tab for channel
    # metadata and a clearer "has X but not Y" note.
    other_has_content: str | None = None
    if not posts and content in {"shorts", "videos"}:
        other = "videos" if content == "shorts" else "shorts"
        try:
            oinfo, oentries = _flat_entries(
                youtube_tab_url(username, other),
                limit=1,
                cookies_from_browser=cookies_from_browser,
                cookiefile=cookiefile,
                verbose=verbose,
            )
            if display is None:
                display = oinfo.get("uploader") or oinfo.get("channel") or oinfo.get("title")
                if isinstance(display, str):
                    for suffix in (" - Videos", " - Shorts", " - Live"):
                        if display.endswith(suffix):
                            display = display[: -len(suffix)]
                            break
            if followers is None:
                followers = _as_int(oinfo.get("channel_follower_count"))
            if oentries:
                other_has_content = other
            elif other not in missing_tabs:
                # Tab exists but empty — still counts as "has the tab"
                other_has_content = None
        except RuntimeError:
            pass

    note = _youtube_tab_note(
        content=content,
        limit=limit,
        missing_tabs=missing_tabs,
        empty_tabs=empty_tabs,
        tab_counts=tab_counts,
        other_has_content=other_has_content,
    )

    return {
        "platform": "youtube",
        "username": username,
        "display_name": display,
        "followers": followers,
        "profile_url": primary_url or youtube_tab_url(username, "videos"),
        "posts": posts,
        "count": len(posts),
        "source": "yt-dlp",
        "youtube_content": content,
        "missing_tabs": missing_tabs or None,
        "empty_tabs": empty_tabs or None,
        "note": note,
    }


def _youtube_tab_note(
    *,
    content: str,
    limit: int,
    missing_tabs: list[str],
    empty_tabs: list[str],
    tab_counts: dict[str, int],
    other_has_content: str | None,
) -> str:
    """Human-readable note for YouTube tab selection / empty results."""
    absent = set(missing_tabs) | set(empty_tabs)

    if content == "shorts" and "shorts" in absent:
        if other_has_content == "videos":
            return (
                "This channel has no Shorts. It does have Videos — "
                "use --content videos (or both)."
            )
        if "shorts" in missing_tabs:
            return "This channel has no Shorts tab."
        return "This channel has no Shorts."

    if content == "videos" and "videos" in absent:
        if other_has_content == "shorts":
            return (
                "This channel has no Videos. It does have Shorts — "
                "use --content shorts (or both)."
            )
        if "videos" in missing_tabs:
            return "This channel has no Videos tab."
        return "This channel has no Videos."

    if content == "both":
        parts: list[str] = []
        if "shorts" in absent:
            parts.append(
                "no Shorts"
                + (" tab" if "shorts" in missing_tabs else "")
            )
        if "videos" in absent:
            parts.append(
                "no Videos"
                + (" tab" if "videos" in missing_tabs else "")
            )
        if parts and (tab_counts.get("videos") or tab_counts.get("shorts")):
            returned = []
            if tab_counts.get("videos"):
                returned.append("Videos")
            if tab_counts.get("shorts"):
                returned.append("Shorts")
            return (
                f"This channel has {' and '.join(parts)}. "
                f"Returned {' + '.join(returned)} only."
            )
        if parts:
            return f"This channel has {' and '.join(parts)}."
        return f"YouTube /videos + /shorts ({limit} each)."

    return {
        "videos": "YouTube /videos tab (default).",
        "shorts": "YouTube /shorts tab only.",
    }.get(content, "YouTube channel feed.")
