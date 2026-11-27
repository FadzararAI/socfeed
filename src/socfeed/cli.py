from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from . import __version__
from .discover import discover_posts_many
from .discover_filters import POSTED_CHOICES, SORT_CHOICES
from .profile import profile_posts_many
from .schema import public_row


def _format_feed(result: dict[str, Any], *, enrich: bool) -> dict[str, Any]:
    out: dict[str, Any] = {
        "platform": result.get("platform"),
        "username": result.get("username"),
        "display_name": result.get("display_name"),
        "followers": result.get("followers"),
        "profile_url": result.get("profile_url"),
        "count": result.get("count"),
        "source": result.get("source"),
        "youtube_content": result.get("youtube_content"),
        "missing_tabs": result.get("missing_tabs"),
        "empty_tabs": result.get("empty_tabs"),
        "note": result.get("note"),
        "status": result.get("status"),
        "posts": [
            public_row(p) if enrich else {
                k: p.get(k)
                for k in (
                    "platform", "url", "id", "username", "caption", "likes",
                    "comments", "reposts", "shares", "bookmarks", "views",
                    "post_date", "kind", "duration", "status", "error",
                )
                if k in p or p.get(k) is not None
            }
            for p in (result.get("posts") or [])
        ],
    }
    if result.get("ref") is not None:
        out["ref"] = result["ref"]
    if result.get("error") is not None:
        out["error"] = result["error"]
    return out


def _format_discover(result: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "platform": result.get("platform"),
        "mode": result.get("mode"),
        "query": result.get("query"),
        "url": result.get("url"),
        "sort": result.get("sort"),
        "posted": result.get("posted"),
        "count": result.get("count"),
        "source": result.get("source"),
        "note": result.get("note"),
        "status": result.get("status"),
        "posts": [
            {
                k: p.get(k)
                for k in (
                    "platform", "url", "id", "username", "display_name", "caption",
                    "likes", "comments", "reposts", "shares", "bookmarks", "views",
                    "post_date", "duration", "status", "error",
                )
                if k in p or p.get(k) is not None
            }
            for p in (result.get("posts") or [])
        ],
    }
    if result.get("error") is not None:
        out["error"] = result["error"]
    return out


def _cmd_profile(args: argparse.Namespace) -> int:
    if not args.refs:
        raise SystemExit(
            "at least one profile URL / @handle is required.\n"
            "Search:   socfeed search <keyword> --platform tiktok\n"
            "Hashtag:  socfeed hashtag <tag> --platform tiktok"
        )
    results = profile_posts_many(
        args.refs,
        platform=args.platform,
        limit=args.limit,
        enrich=args.enrich,
        include_replies=args.include_replies,
        include_reposts=args.include_reposts,
        youtube_content=args.content,
        cookies_from_browser=args.cookies_from_browser,
        cookiefile=args.cookiefile,
        verbose=args.verbose,
    )
    printable = [_format_feed(r, enrich=args.enrich) for r in results]
    out = printable if len(printable) > 1 else printable[0]
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if all(r.get("status") != "fail" for r in results) else 1


def _cmd_discover(args: argparse.Namespace, *, mode: str) -> int:
    results = discover_posts_many(
        args.queries,
        platform=args.platform,
        mode=mode,  # type: ignore[arg-type]
        limit=args.limit,
        sort=args.sort,
        posted=args.posted,
        proxy=args.proxy,
        headless=not args.headed,
    )
    printable = [_format_discover(r) for r in results]
    out = printable if len(printable) > 1 else printable[0]
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if all(r.get("status") != "fail" for r in results) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="socfeed",
        description="List recent public posts from profiles, or discover via search/hashtag.",
    )
    parser.add_argument("--version", action="version", version=f"socfeed {__version__}")
    sub = parser.add_subparsers(dest="command")

    # Default: profile refs as positional args (no subcommand)
    parser.add_argument("refs", nargs="*", help="Profile URL(s) or @handle(s) (default command)")
    parser.add_argument(
        "--platform",
        choices=["youtube", "tiktok", "x", "instagram", "threads", "facebook"],
        help="Required when a profile ref is a bare @handle",
    )
    parser.add_argument("--limit", type=int, default=12, help="Max posts (default 12)")
    parser.add_argument(
        "--enrich",
        action="store_true",
        help="Re-scrape each post via socmeta for full engagement metrics",
    )
    parser.add_argument(
        "--include-replies",
        action="store_true",
        help="Include replies / thread continuations (X)",
    )
    parser.add_argument(
        "--include-reposts",
        action="store_true",
        help="Include retweets of other accounts (X)",
    )
    parser.add_argument(
        "--content",
        choices=["videos", "shorts", "both"],
        default=None,
        help="YouTube tab: videos (default), shorts only, or both (limit each)",
    )
    parser.add_argument("--cookies-from-browser", default=None)
    parser.add_argument("--cookiefile", default=None)
    parser.add_argument("-v", "--verbose", action="store_true")

    def _add_discover_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("queries", nargs="+", help="Keyword(s) or hashtag(s)")
        p.add_argument(
            "--platform",
            choices=["tiktok"],
            default="tiktok",
            help="Platform (currently tiktok only)",
        )
        p.add_argument("--limit", type=int, default=20, help="Max posts (default 20)")
        p.add_argument(
            "--sort",
            choices=list(SORT_CHOICES),
            default="relevant",
            help="relevant (default), likes, or newest",
        )
        p.add_argument(
            "--posted",
            choices=list(POSTED_CHOICES),
            default="all",
            help="Time window: all, day (24h), week, month, quarter, halfyear",
        )
        p.add_argument("--proxy", default=None, help="Playwright proxy URL, e.g. http://host:port")
        p.add_argument(
            "--headed",
            action="store_true",
            help="Show browser window (sometimes helps with TikTok bot checks)",
        )

    p_search = sub.add_parser("search", help="Discover posts by keyword search")
    _add_discover_args(p_search)
    p_tag = sub.add_parser("hashtag", help="Discover posts by hashtag / tag page")
    _add_discover_args(p_tag)

    args = parser.parse_args(argv)

    if args.command == "search":
        return _cmd_discover(args, mode="search")
    if args.command == "hashtag":
        return _cmd_discover(args, mode="hashtag")
    return _cmd_profile(args)


if __name__ == "__main__":
    sys.exit(main())
