# socfeed

List **recent public posts** from a social profile URL or `@handle`, with optional **keyword / hashtag discovery** (TikTok first).

This is a **separate runtime** from [socmeta](https://github.com/FadzararAI/socmeta) (single-post metadata + comments). Use `socfeed` for profiles/discovery, `socmeta` for post URLs.

Detailed write-up (metrics, parameters, limits, challenges, blockers) by feature:

- **[Profile scraper](docs/CAPABILITIES.md#1-profile-scraper)** — working (6 platforms)
- **[Keywords / hashtag scraper (ongoing)](docs/CAPABILITIES.md#2-keywords--hashtag-scraper-ongoing)** — progress table, per-platform blockers, roadmap

Post extract + comments: **[socmeta CAPABILITIES](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md)**.

```
profile URL / @handle → recent posts
                      → optional --enrich (full metrics per post via socmeta)

search / hashtag      → discover posts (TikTok CLI today; see capabilities doc)
```

| Platform  | Feed source                                      |
|-----------|--------------------------------------------------|
| YouTube   | `/videos` (default), `/shorts`, or both          |
| TikTok    | yt-dlp `@user` playlist                          |
| X         | FixTweet profile statuses (no replies/reposts by default) |
| Instagram | public profile page (~12 posts)                  |
| Facebook  | timeline GraphQL (posts + reels)                 |
| Threads   | Threads profile posts                            |

## Install

```bash
pip install -e .
# optional: per-post enrich
pip install -e ".[enrich]"   # needs socmeta installed
# optional: TikTok search/hashtag
pip install -e ".[search]" && playwright install chromium
```

## CLI — profiles

```bash
socfeed "https://www.tiktok.com/@blockworkboygaming" --limit 10
socfeed URL1 URL2 --limit 10
socfeed @SmwGwOto --platform x --limit 15
socfeed "https://www.instagram.com/hujat_otomotiff/" --enrich
socfeed "https://www.youtube.com/@brogamal" --limit 5
socfeed "https://www.youtube.com/@brogamal" --content shorts --limit 5
socfeed "https://www.youtube.com/@brogamal" --content both --limit 5
```

### Profile parameters

| Flag | Default | Description |
|------|---------|-------------|
| `--platform` | from URL | Required for bare `@handle` |
| `--limit` | `12` | Max posts (`both` = per YouTube tab) |
| `--enrich` | off | Re-scrape each post via socmeta |
| `--include-replies` | off | X: keep replies / thread continuations |
| `--include-reposts` | off | X: keep retweets of others |
| `--content` | `videos` | YouTube: `videos` · `shorts` · `both` |

## CLI — discovery (TikTok)

```bash
socfeed search cats --platform tiktok --limit 20 --sort newest --posted day
socfeed hashtag funny --platform tiktok --limit 20 --sort likes --posted week
socfeed search "meal prep" fitness --sort relevant --posted month
# if listings come back empty on datacenter IPs:
socfeed search gta6 --posted day --proxy http://user:pass@host:port
```

| Flag | Values | Description |
|------|--------|-------------|
| `--sort` | `relevant` · `likes` · `newest` | Ranking preference |
| `--posted` | `all` · `day` · `week` · `month` · `quarter` · `halfyear` | Recency window |
| `--proxy` | URL | Residential proxy for TikTok listing gates |
| `--headed` | flag | Show the browser window |

## Python

```python
from socfeed import profile_posts, profile_posts_many, discover_posts

feed = profile_posts("https://www.tiktok.com/@uzoneindonesia", limit=10)
for post in feed["posts"]:
    print(post["url"], post.get("views"), post.get("likes"))

feeds = profile_posts_many([URL1, URL2], limit=10)

found = discover_posts("cats", platform="tiktok", mode="search", sort="newest", posted="day")
tag = discover_posts("funny", platform="tiktok", mode="hashtag", sort="likes", posted="week")
```

## Keywords / hashtags — ongoing progress (summary)

| Platform | Progress | Blocker |
|----------|----------|---------|
| TikTok | CLI shipped (`search` / `hashtag`, sort + posted) | Datacenter IP gate → residential `--proxy` |
| YouTube | Probes OK (today/week filters) | Not in CLI yet |
| Threads | Probes OK (~20 posts, no proxy) | Not in CLI yet; no pagination |
| Facebook | Hashtag/Watch partial; posts search blocked | Anonymous SERP gated |
| Instagram | Not started | Login wall |
| X | Not started | Login wall |

Full progress log, parameters, and “what’s needed”: **[docs/CAPABILITIES.md §2](docs/CAPABILITIES.md#2-keywords--hashtag-scraper-ongoing)**.

## Known limits (profiles)

| Area | Limit |
|------|--------|
| Instagram profiles | ~12 posts logged out |
| Threads profiles | ~200 newest posts logged out |
| X defaults | Replies/reposts excluded unless opted in |

## Notes

- YouTube with no Shorts tab returns `status: ok`, empty posts (if `--content shorts`), and a note pointing at Videos.
- `--enrich` calls [socmeta](https://github.com/FadzararAI/socmeta) per post URL.
- See [NOTICE](NOTICE) for third-party attributions.

## License

MIT — see [LICENSE](LICENSE).
