# socfeed capabilities

Terms match [GLOSSARY.md](../GLOSSARY.md).

socfeed has two features:

1. Profile scraper: list recent Posts from a Profile.
2. Keywords / Hashtag scraper: Discovery by Keyword Search or Hashtag. This feature is ongoing.

Post Extract and Comment Threads are in [socmeta](https://github.com/FadzararAI/socmeta). See [socmeta CAPABILITIES](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md).

socfeed does not log in. Each section below states status, metrics, parameters, Limits, challenges, and Blockers.

---

# 1. Profile scraper

Status: Working on YouTube, TikTok, X, Instagram, Facebook, and Threads.

Entry points: `socfeed <profile…>` · `profile_posts()` · `profile_posts_many()`

## 1.1 Function

You give one or more Profile URLs or `@handles`.
socfeed returns recent public Posts from each Feed.
If you set `--enrich`, socfeed calls socmeta once per Post for full engagement fields.

```
profile URL / @handle → platform Feed → posts[]
                       → optional socmeta.extract per Post (--enrich)
```

## 1.2 Metrics

Without `--enrich`: fields from the Feed card. Typical fields are `url`, `id`, `username`, a caption snippet, and partial counts (`likes`, `views`, …) when the card includes them.

With `--enrich`: each Post becomes a socmeta Post row:

`platform`, `url`, `id`, `username`, `display_name`, `caption`, `likes`, `comments`, `reposts`, `shares`, `bookmarks`, `views`, `followers`, `post_date`, `status`, …

Per-platform Post metric coverage is in [socmeta → Post Extract](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md#1-post-extract).

Feed-level fields: `platform`, `username`, `display_name`, `followers`, `profile_url`, `count`, `source`, `note`, `status`. YouTube may also set `youtube_content`, `missing_tabs`, and `empty_tabs`.

## 1.3 Parameters

| Parameter | Default | Detail |
|-----------|---------|--------|
| `refs` | required | One or more Profile URLs or `@handles` (bulk OK) |
| `--platform` | from URL | Required when the ref is a bare `@handle` |
| `--limit` | `12` | Max Posts. For YouTube `--content both`, the limit is per tab |
| `--enrich` | off | Full metrics via socmeta (one HTTP extract per Post) |
| `--include-replies` | off | X only: keep reply and thread-continuation statuses |
| `--include-reposts` | off | X only: keep retweets of other accounts |
| `--content` | `videos` | YouTube only: `videos` · `shorts` · `both` |
| `--cookies-from-browser` / `--cookiefile` | none | Passed to yt-dlp-backed paths |
| `-v` | off | Verbose logs |

## 1.4 Per-platform details

| Platform | How the Feed is read | Practical depth |
|----------|----------------------|-----------------|
| YouTube | Channel `/videos`, `/shorts`, or both | Tab must exist. Missing Shorts → empty list + note, not a hard crash |
| TikTok | yt-dlp user playlist | Depends on yt-dlp / TikTok extractor health |
| X | FixTweet profile statuses | Replies and reposts are removed unless you set the flags. Transient FixTweet 404s are retried |
| Instagram | Public profile HTML grid | About ~12 Posts. No reliable anonymous cursor |
| Facebook | Timeline GraphQL (posts + reels) | Numeric `profile.php?id=` uses alternate tabs. Depth varies |
| Threads | Public profile GraphQL / page | About ~200 newest Posts, then the list ends |

## 1.5 Limits

| Limit | Detail |
|-------|--------|
| Instagram ~12 Posts | Logged-out Profile HTML only embeds the first grid page |
| Threads ~200 Posts | Logged-out pagination stops. Older history is not served anonymously |
| X posts-only default | Replies and reposts are filtered unless you opt in |
| Enrich cost | `--enrich` turns 1 Feed call into `1 + N` Post extracts |
| Sequential bulk Profiles | `profile_posts_many` runs one Profile after another |
| Soft rate Limits | Many Profiles or Enriches in a burst can yield empty GraphQL or yt-dlp failures |

## 1.6 Challenges

| Challenge | Detail |
|-----------|--------|
| Feed metrics vs Post-page metrics | Grid and timeline cards often omit exact likes and views until Enrich |
| YouTube Shorts tab missing | A channel without Shorts must not be treated as extractor failure |
| Facebook Profile URL shapes | Slug vs `profile.php?id=` need different Feed entry points |
| yt-dlp TikTok user lists | Upstream periodically marks TikTok user extractors broken |
| Empty creator vs gate | A real empty Shorts tab and a blocked Feed can both look empty. Notes try to clarify |

## 1.7 Blockers

| Blocker | Why | What is needed |
|---------|-----|----------------|
| Private or banned Profile | Not visible logged out | Login with access. Out of scope |
| Instagram deep timeline | Cursors and app APIs expect a session | IG cookies or mobile session |
| Threads full history | Product caps anonymous pagination | Official API or login |
| TikTok Profile via broken yt-dlp path | Extractor or app-info outage | yt-dlp update, cookies, or alternate web playlist API |
| X FixTweet outage | Third-party dependency | Retry later or use another timeline provider |

---

# 2. Keywords / Hashtag scraper (ongoing)

Feature status: ongoing. Not complete across platforms.

This section is the progress log: what shipped, what probes proved, what is blocked, and what each platform still needs.

## 2.0 Current progress

| Platform | Keyword Search | Hashtag | In CLI? | Progress | Main Blocker now |
|----------|:--------------:|:-------:|:-------:|----------|------------------|
| TikTok | Built | Built | Yes (`search` / `hashtag`) | Code and filters (`--sort`, `--posted`) shipped. Live pulls are often empty on datacenter IPs | IP / bot gate. Needs Residential Proxy via `--proxy` |
| YouTube | Proven in probes | N/A (search filters cover recency) | No | Innertube + yt-dlp `ytsearch` return real results (example: `gta6`, today/week) | Wiring into `socfeed search --platform youtube` |
| Threads | Proven in probes | Tag URL exists upstream; not wrapped yet | No | Logged-out `/search` returns ~20 Posts (`default` / `recent`). No proxy needed in tests | Wiring. Accept no pagination (~18–24 cap) |
| Facebook | Weak / blocked | Partial (pages load) | No | `/search/posts` empty or 404 logged out here. `/hashtag/…` and `/watch/explore/…` returned public `gta6` media | Anonymous posts search gated. Only approximate substitutes |
| Instagram | Blocked | Weak Top-only | No | Not started. Surfaces redirect or require a session | Login wall |
| X | Blocked | N/A | No | Not started. Search redirects to login. FixTweet has no search | Login wall. No public search API |

Shipped so far (TikTok only):

- CLI: `socfeed search <keyword…>` · `socfeed hashtag <tag…>`
- API: `discover_posts()` · `discover_posts_many()`
- Filters: `--sort relevant|likes|newest` · `--posted all|day|week|month|quarter|halfyear`
- Ops: `--proxy`, `--headed`, Playwright capture of signed listing XHRs
- Failure mode: empty listing XHRs → `status: fail` with an explicit IP-gate message

Not shipped yet:

- `socfeed search --platform youtube|threads|facebook|…`
- First-class Facebook Hashtag / Watch-explore mode (probed only)
- Any Instagram or X Keyword Search path under the no-login design

Entry points today (TikTok): `socfeed search …` · `socfeed hashtag …` · `discover_posts()` · `discover_posts_many()`

## 2.1 Function

Find Posts by Keyword Search or Hashtag.
You can set Sort and a recency window (`day`, `week`, …).
No login.

```
keyword / tag → platform Discovery surface → posts[]
             → --sort · --posted filters
```

Discovery endpoints are gated more tightly than Profile Feeds or single-Post Extract.

## 2.2 Metrics

When a result row is returned, fields match a light Feed Post: `url`, `id`, `username`, `display_name`, `caption`, `likes`, `comments`, `shares`, `bookmarks`, `views`, `post_date`, `duration`, `status`.

Discovery envelope: `platform`, `mode` (`search`|`hashtag`), `query`, `sort`, `posted`, `count`, `source`, `note`, `status`, `error`.

## 2.3 Parameters (TikTok CLI)

| Parameter | Values | Detail |
|-----------|--------|--------|
| `queries` | required | One or more keywords or tags (bulk OK) |
| `--platform` | `tiktok` (only) | Other platforms are not in the CLI yet |
| `--limit` | default `20` | Max Posts returned after filters |
| `--sort` | `relevant` · `likes` · `newest` | Ranking preference |
| `--posted` | `all` · `day` · `week` · `month` · `quarter` · `halfyear` | Recency window (`day` ≈ 24h) |
| `--proxy` | URL | Playwright proxy. Use a Residential Proxy if gated |
| `--headed` | flag | Visible browser. Sometimes helps bot checks |

Requires: `pip install 'socfeed[search]' && playwright install chromium`.

TikTok mapping: search URLs get `sort_type` + `publish_time`. Hashtag pages have no stable server time filter, so `--posted` is applied client-side after capture (may need over-fetch).

## 2.4 Platform status

### 2.4.1 TikTok — implemented, often IP-gated

| | Detail |
|--|--------|
| Status | CLI + API exist (`search` / `hashtag`) |
| How | Playwright loads the public page and captures signed listing XHRs (`/api/search/item/full/`, `/api/challenge/item_list/`) |
| Limits | Listing depth is whatever the page paginates while scrolling. Still a sample, not the full index |
| Challenges | Requests must be signed (`X-Bogus` / `X-Gnarly` / …). Signing alone is not enough on bad IPs |
| Blocker | Datacenter and cloud IPs often get HTTP 200 + empty body (`tt_orcas_res: 1`) on search and Hashtag. For You may still work on the same machine |
| Why | Endpoint-specific anti-bot / IP reputation. Search and Hashtag are stricter than For You |
| What is needed | Residential (or clean) egress via `--proxy`, or run on a residential network. Login is not required for public tags and search when the IP is trusted |

### 2.4.2 YouTube — works in probes, CLI not wired

| | Detail |
|--|--------|
| Status | Ongoing. Extractor path proven (innertube + yt-dlp `ytsearch`) |
| How | Guest `youtubei/v1/search` with filter params (today / this week / upload date / relevance) |
| Limits | Soft quotas. Ranking is Google’s. “Today” is YouTube’s bucket, not our own timestamp predicate |
| Challenges | Innertube `params` blobs are opaque and can rotate |
| Blocker (product) | Not exposed as `socfeed search --platform youtube` yet |
| Why it is easier than TikTok | Anonymous search API still returns full JSON without a Residential Proxy in normal conditions |
| What is needed | Wire CLI/API: map `--sort` / `--posted` → innertube params. No login required for public results |

### 2.4.3 Threads — works in probes, CLI not wired

| | Detail |
|--|--------|
| Status | Ongoing. Vendored scraper `search()` proven (example: `gta6`) |
| How | Logged-out `/search?q=…&serp_type=default|recent` with embedded JSON |
| Limits | About 18–24 Posts. No next page. A re-query only reshuffles the sample |
| Challenges | No native day/week API. `--posted` would be client-side on that one page |
| Blocker (product) | Not exposed as `socfeed search --platform threads` yet |
| Why it works logged out | Threads still embeds one search page for anonymous visitors |
| What is needed for full keyword monitoring | Accept the ~20-Post sample, or use Meta’s official Keyword Search API (app review + `threads_keyword_search`). That API is outside this no-login design |

### 2.4.4 Facebook — partial substitutes only

| | Detail |
|--|--------|
| Status | Ongoing / weak. Not in CLI |
| Blocked path | `/search/posts/?q=…` often empty or 404 for logged-out clients |
| Weaker paths that still load | `/hashtag/<tag>`, `/watch/explore/<query>` can return public posts and reels |
| Limits | No reliable native 24h control. Hashtag pages can be very thin. Watch explore is not posts search |
| Challenges | Fuzzy ranking. GraphQL search docs change. Date filters on FB search are noisy even when they work elsewhere |
| Why posts search fails | Meta tightened anonymous search. Many egresses never receive the result module |
| What is needed | Residential IP + a still-live logged-out search GraphQL path, or accept Hashtag/Watch as approximate Discovery, or login (out of scope) |

### 2.4.5 Instagram — login wall

| | Detail |
|--|--------|
| Status | Not started in socfeed (blocked by platform surface) |
| Blocker | Keyword Search UI/GraphQL expect an authenticated viewer. `/explore/search` redirects to login. Hashtag “recent” is commonly login-only. Logged-out tags show a small Top mix only |
| Why | Meta moved search behind session / `xdt_viewer` checks (2025–2026) |
| What is needed | Real Instagram cookies + continuous anti-bot maintenance. Out of scope for no-login socfeed. Tiny anonymous “popular” batches (~12) are not a substitute for Keyword Search + day filter |

### 2.4.6 X — login wall

| | Detail |
|--|--------|
| Status | Not started in socfeed (blocked) |
| Blocker | `x.com/search` redirects to login. Guest search endpoints 404. FixTweet has no search (Profile + conversation only). Public Nitter-style mirrors are mostly offline or captcha-gated |
| Why | Anonymous search was removed when X commercialized the API |
| What is needed | Authenticated X account (cookie or API bearer with search) or a maintained mirror. Out of scope. Profile Feeds for known handles still work via FixTweet (see Profile scraper) |

## 2.5 Cross-cutting challenges

| Challenge | Detail |
|-----------|--------|
| Empty is ambiguous | Zero Posts may mean no matches or an IP/login gate. TikTok emits an explicit gate error when listing XHRs are empty |
| Sort on a capped sample | Client-side `top` / `newest` only reorder what was fetched, not the whole index |
| Proxy ops | A Residential Proxy is part of the TikTok Discovery runtime on bad IPs |
| Scope control | Official APIs (Meta Threads Keyword Search, X API) need app review or paid tiers. They stay outside this no-login design |

## 2.6 Roadmap

1. Wire YouTube and Threads into `socfeed search --platform …`.
2. Keep the TikTok path. Document `--proxy` as required when gated.
3. Optionally add Facebook Hashtag / Watch explore as an approximate mode, labeled clearly (not true posts search).
4. Keep Instagram and X Keyword Search documented as blocked until scope changes.

---

# 3. Related: Post Extract and Comment Threads

Those features are in socmeta:

- [Post Extract](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md#1-post-extract)
- [Comment Threads](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md#2-comment-threads)

---

## Error model

- `status: "ok"` / `status: "fail"` per Profile or Discovery query.
- Bulk APIs return one object per input. One failure does not stop the batch.
- TikTok Discovery gate → fail with a message that points at `--proxy`.

## License / notices

MIT — [LICENSE](../LICENSE). Third-party attributions — [NOTICE](../NOTICE).
