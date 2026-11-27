# socfeed

List **recent public posts** from a social profile URL or `@handle`, with optional **keyword / hashtag discovery** (TikTok first).

This is a **separate runtime** from [socmeta](https://github.com/FadzararAI/socmeta) (single-post metadata + comments). Use `socfeed` for profiles/discovery, `socmeta` for post URLs.

Detailed write-up (metrics, parameters, limits, challenges, blockers) by feature:

- **[Profile scraper](docs/CAPABILITIES.md#1-profile-scraper)**
- **[Keywords / hashtag discovery (ongoing)](docs/CAPABILITIES.md#2-keywords--hashtag-discovery-ongoing)**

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

## Known limits (summary)

| Area | Limit |
|------|--------|
| Instagram profiles | ~12 posts logged out |
| Threads profiles | ~200 newest posts logged out |
| TikTok search/hashtag | Often empty on datacenter IPs — needs **residential proxy** |
| YouTube / Threads keyword search | Works in probes; **not wired to CLI yet** |
| Instagram / X keyword search | **Login-walled** for anonymous clients |
| Facebook posts search | Often blocked logged out; hashtag / Watch explore are weaker substitutes |

Details and “what it would take to fix” each blocker: **[docs/CAPABILITIES.md](docs/CAPABILITIES.md)**.

## Notes

- YouTube with no Shorts tab returns `status: ok`, empty posts (if `--content shorts`), and a note pointing at Videos.
- `--enrich` calls [socmeta](https://github.com/FadzararAI/socmeta) per post URL.
- See [NOTICE](NOTICE) for third-party attributions.

## License

MIT — see [LICENSE](LICENSE).
