# socfeed — capabilities by feature

`socfeed` covers **profile scraping** (list recent posts from a profile) and an **ongoing keywords / hashtags scraper** ([§2](#2-keywords--hashtag-scraper-ongoing) — progress table, shipped vs not shipped, per-platform blockers).  
Single-post metrics and comment threads live in [`socmeta`](https://github.com/FadzararAI/socmeta) — see [socmeta CAPABILITIES](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md).

No login is used. Each section below is self-contained: status, metrics, parameters, limits, challenges, and blockers (with why + what it would take).

---

# 1. Profile scraper

**Status:** Working on YouTube, TikTok, X, Instagram, Facebook, Threads.  
**Entry points:** `socfeed <profile…>` · `profile_posts()` · `profile_posts_many()`

## 1.1 What it does

Given one or more **profile URLs or `@handles`**, list recent **public** posts. Optionally **`--enrich`** each post through `socmeta` for full engagement fields.

```
profile URL / @handle → platform feed → posts[]
                       → optional socmeta.extract per post (--enrich)
```

## 1.2 Metrics

**Without `--enrich`:** whatever the feed embed provides — typically `url`, `id`, `username`, caption snippet, and partial counts (`likes` / `views` / … when present).

**With `--enrich`:** each post is re-fetched as a socmeta post row:

`platform`, `url`, `id`, `username`, `display_name`, `caption`, `likes`, `comments`, `reposts`, `shares`, `bookmarks`, `views`, `followers`, `post_date`, `status`, …

Per-platform post metric availability is documented in [socmeta → Post extractor](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md#1-post-extractor).

**Feed-level fields:** `platform`, `username`, `display_name`, `followers`, `profile_url`, `count`, `source`, `note`, `status`, plus YouTube `youtube_content` / `missing_tabs` / `empty_tabs` when relevant.

## 1.3 Parameters

| Parameter | Default | Detail |
|-----------|---------|--------|
| `refs` | required | One or more profile URLs or `@handles` (bulk OK) |
| `--platform` | from URL | Required when the ref is a bare `@handle` |
| `--limit` | `12` | Max posts; for YouTube `--content both`, limit is **per tab** |
| `--enrich` | off | Full metrics via socmeta (one HTTP extract per post) |
| `--include-replies` | off | **X only** — keep reply / thread-continuation statuses |
| `--include-reposts` | off | **X only** — keep retweets of other accounts |
| `--content` | `videos` | **YouTube only** — `videos` · `shorts` · `both` |
| `--cookies-from-browser` / `--cookiefile` | none | Passed to yt-dlp-backed paths |
| `-v` | off | Verbose logs |

## 1.4 Per-platform details

| Platform | How the feed is read | Practical depth |
|----------|----------------------|-----------------|
| YouTube | Channel `/videos`, `/shorts`, or both | Tab must exist; missing Shorts → empty + note, not a hard crash |
| TikTok | yt-dlp user playlist | Depends on yt-dlp/TikTok extractor health |
| X | FixTweet profile statuses | Replies/reposts stripped unless flags set; transient FixTweet 404s are retried |
| Instagram | Public profile HTML grid | About **~12** posts; no reliable anonymous cursor |
| Facebook | Timeline GraphQL (posts + reels) | Numeric `profile.php?id=` uses alternate tabs; depth varies |
| Threads | Public profile GraphQL / page | About **~200** newest posts, then the list ends |

## 1.5 Limits

| Limit | Detail |
|-------|--------|
| Instagram ~12 posts | Logged-out profile only embeds the first grid page |
| Threads ~200 posts | Logged-out pagination stops; older history is not served anonymously |
| X “posts only” default | Replies and reposts are filtered unless you opt in |
| Enrich cost | `--enrich` turns 1 feed call into `1 + N` post extracts |
| Sequential bulk profiles | `profile_posts_many` is one profile after another |
| Soft rate limits | Bursting many profiles/enriches can yield empty GraphQL or yt-dlp failures |

## 1.6 Challenges

| Challenge | Detail |
|-----------|--------|
| Feed metrics ≠ post-page metrics | Grid/timeline cards often omit exact likes/views until enrich |
| YouTube Shorts tab absence | Channels without Shorts must not be treated as extractor failure |
| Facebook profile URL shapes | Slug vs `profile.php?id=` need different feed entry points |
| yt-dlp TikTok user lists | Upstream periodically marks TikTok user extractors broken |
| Distinguishing empty creator vs gate | A real empty Shorts tab and a blocked feed can both look empty — notes try to clarify |

## 1.7 Blockers (profile scraper)

| Blocker | Why | What’s needed |
|---------|-----|----------------|
| Private / banned profile | Not visible logged out | Login with access — **out of scope** |
| Instagram deep timeline | Cursors and app APIs expect a session | IG cookies / mobile session |
| Threads full history | Product caps anonymous pagination | Official API or login |
| TikTok profile via broken yt-dlp path | Extractor/app-info outage | yt-dlp update, cookies, or alternate web playlist API |
| X FixTweet outage | Third-party dependency | Retry later or alternate timeline provider |

---

# 2. Keywords / hashtag scraper (ongoing)

> **Feature status: ONGOING** — not feature-complete across platforms.  
> This section is the living progress log: what shipped, what was proven in probes, what is blocked, and what each platform still needs.

## 2.0 Current progress

| Platform | Keyword search | Hashtag / tag | In CLI? | Progress | Main blocker right now |
|----------|:--------------:|:-------------:|:-------:|----------|------------------------|
| **TikTok** | Built | Built | **Yes** (`search` / `hashtag`) | Code + filters (`--sort`, `--posted`) shipped; live pulls often empty on datacenter IPs | **IP / bot gate** — needs residential `--proxy` |
| **YouTube** | Proven in probes | N/A (search filters cover recency) | **No** | Innertube + yt-dlp `ytsearch` return real results (e.g. `gta6`, today/week) | **Wiring** — map into `socfeed search --platform youtube` |
| **Threads** | Proven in probes | Tag URL exists upstream; not wrapped yet | **No** | Logged-out `/search` returns ~20 posts (`default` / `recent`); no proxy needed in tests | **Wiring** + accept **no pagination** (~18–24 cap) |
| **Facebook** | Weak / blocked | Partial (page loads) | **No** | `/search/posts` empty/404 logged out here; `/hashtag/…` and `/watch/explore/…` returned public `gta6` media | **Anonymous posts search gated**; only approximate substitutes |
| **Instagram** | Blocked | Weak Top-only | **No** | Not started — surfaces redirect or require session | **Login wall** |
| **X** | Blocked | N/A | **No** | Not started — search redirects to login; FixTweet has no search | **Login wall** / no public search API |

**Shipped so far (TikTok only)**

- CLI: `socfeed search <keyword…>` · `socfeed hashtag <tag…>`
- API: `discover_posts()` · `discover_posts_many()`
- Filters: `--sort relevant|likes|newest` · `--posted all|day|week|month|quarter|halfyear`
- Ops: `--proxy`, `--headed`, Playwright capture of signed listing XHRs
- Failure mode: empty listing XHRs → `status: fail` with an explicit IP-gate message

**Not shipped yet**

- `socfeed search --platform youtube|threads|facebook|…`
- First-class Facebook hashtag / Watch-explore mode (only probed)
- Any Instagram or X keyword path under the no-login design

**Entry points (TikTok today):** `socfeed search …` · `socfeed hashtag …` · `discover_posts()` · `discover_posts_many()`

## 2.1 What it is trying to do

Find posts by **keyword** or **hashtag/tag**, with optional **sort** and **recency window** (day / week / …), without logging in.

```
keyword / tag → platform discovery surface → posts[]
             → --sort · --posted filters
```

This is harder than profiles or single-post extract: discovery endpoints are the most aggressively gated.

## 2.2 Metrics (when a result row is returned)

Same shape as a light feed post: `url`, `id`, `username`, `display_name`, `caption`, `likes`, `comments`, `shares`, `bookmarks`, `views`, `post_date`, `duration`, `status`.

Discovery envelope: `platform`, `mode` (`search`|`hashtag`), `query`, `sort`, `posted`, `count`, `source`, `note`, `status`, `error`.

## 2.3 Parameters (TikTok CLI)

| Parameter | Values | Detail |
|-----------|--------|--------|
| `queries` | required | One or more keywords or tags (bulk OK) |
| `--platform` | `tiktok` (only) | Other platforms not in CLI yet |
| `--limit` | default `20` | Max posts returned after filters |
| `--sort` | `relevant` · `likes` · `newest` | Ranking preference |
| `--posted` | `all` · `day` · `week` · `month` · `quarter` · `halfyear` | Recency window (`day` = ~24h) |
| `--proxy` | URL | Playwright proxy — use **residential** if gated |
| `--headed` | flag | Visible browser; sometimes helps bot checks |

Requires: `pip install 'socfeed[search]' && playwright install chromium`.

**TikTok mapping:** search URLs get `sort_type` + `publish_time`. Hashtag pages lack a stable server time filter, so `--posted` is applied **client-side** after capture (may need over-fetch).

## 2.4 Platform-by-platform status

### 2.4.1 TikTok — implemented, often IP-gated

| | Detail |
|--|--------|
| **Status** | CLI + API exist (`search` / `hashtag`) |
| **How** | Playwright loads the public page and captures signed listing XHRs (`/api/search/item/full/`, `/api/challenge/item_list/`) |
| **Limits** | Listing depth is whatever the page paginates while scrolling; still a sample, not the full index |
| **Challenges** | Requests must be signed (`X-Bogus` / `X-Gnarly` / …). Signing alone is not enough on bad IPs |
| **Blocker** | Datacenter / cloud IPs frequently get **HTTP 200 + empty body** (`tt_orcas_res: 1`) on search/hashtag, while For You may still work on the same machine |
| **Why** | Endpoint-specific anti-bot / IP reputation — search and hashtag are stricter than FYP |
| **What’s needed** | Residential (or clean) egress via `--proxy`, or run on a residential network. Login is not required for public tags/search when the IP is trusted |

### 2.4.2 YouTube — works in probes, CLI not wired yet

| | Detail |
|--|--------|
| **Status** | Ongoing — extractor path proven (innertube + yt-dlp `ytsearch`) |
| **How** | Guest `youtubei/v1/search` with filter params (today / this week / upload date / relevance) |
| **Limits** | Soft quotas; ranking is Google’s; “today” is YouTube’s bucket, not our own timestamp predicate |
| **Challenges** | Innertube `params` blobs are opaque and can rotate |
| **Blocker (product)** | Not exposed as `socfeed search --platform youtube` yet |
| **Why it’s easier than TikTok** | Anonymous search API still returns full JSON without residential proxy in normal conditions |
| **What’s needed** | Wire CLI/API: map `--sort` / `--posted` → innertube params; no login required for public results |

### 2.4.3 Threads — works in probes, CLI not wired yet

| | Detail |
|--|--------|
| **Status** | Ongoing — vendored scraper `search()` proven (e.g. `gta6`) |
| **How** | Logged-out `/search?q=…&serp_type=default|recent` with embedded JSON |
| **Limits** | About **18–24** posts; **no next page**; re-query only reshuffles the sample |
| **Challenges** | No native day/week API — `--posted` would be client-side on that one page |
| **Blocker (product)** | Not exposed as `socfeed search --platform threads` yet |
| **Why it works logged out** | Threads still embeds one SERP for anonymous visitors |
| **What’s needed for “complete” keyword monitoring** | Either accept the ~20-post sample, or use Meta’s official Keyword Search API (app review + `threads_keyword_search`) — outside this no-login design |

### 2.4.4 Facebook — partial substitutes only

| | Detail |
|--|--------|
| **Status** | Ongoing / weak — **not** in CLI |
| **Blocked path** | `/search/posts/?q=…` often empty or 404 for logged-out clients |
| **Weaker paths that still load** | `/hashtag/<tag>`, `/watch/explore/<query>` can return public posts/reels |
| **Limits** | No reliable native 24h control; hashtag pages can be very thin; Watch explore is not the same as posts search |
| **Challenges** | Fuzzy ranking; GraphQL search docs churn; date filters on FB search are noisy even when they work elsewhere |
| **Why posts search fails** | Meta tightened anonymous SERP; many egresses never receive the result module |
| **What’s needed** | Residential IP + a still-live logged-out search GraphQL path, **or** accept hashtag/Watch as approximate discovery, **or** login (out of scope) |

### 2.4.5 Instagram — login-walled

| | Detail |
|--|--------|
| **Status** | Not started in socfeed (blocked by platform policy/surface) |
| **Blocker** | Keyword search UI/GraphQL expect an authenticated viewer; `/explore/search` redirects to login. Hashtag “recent” is commonly login-only; logged-out tags show a small Top mix only |
| **Why** | Meta moved search behind session / `xdt_viewer` checks (2025–2026) |
| **What’s needed** | Real Instagram cookies + continuous anti-bot maintenance — **out of scope** for no-login socfeed. Tiny anonymous “popular” batches (~12) are not a substitute for keyword+day search |

### 2.4.6 X — login-walled

| | Detail |
|--|--------|
| **Status** | Not started in socfeed (blocked) |
| **Blocker** | `x.com/search` redirects to login; guest search endpoints 404; FixTweet has **no search** (profile + conversation only); public Nitter-style mirrors are mostly offline/captcha |
| **Why** | Anonymous search was removed as X commercialized the API |
| **What’s needed** | Authenticated X account (cookie or API bearer with search) or a maintained mirror — **out of scope**. Profile timelines for **known handles** still work via FixTweet (see Profile scraper) |

## 2.5 Cross-cutting challenges (discovery)

| Challenge | Detail |
|-----------|--------|
| “Empty” is ambiguous | Zero posts may mean no matches **or** an IP/login gate — TikTok path emits an explicit gate error when listing XHRs are empty |
| Sort on a capped sample | Client-side `top`/`newest` only reorder what was fetched, not the whole index |
| Proxy ops | Residential proxies become part of the runtime for TikTok discovery, not an optional nice-to-have on bad IPs |
| Scope control | Official APIs (Meta Threads Keyword Search, X API) need app review / paid tiers — deliberately separate from this project’s no-login stance |

## 2.6 What’s next (ongoing roadmap)

1. Wire **YouTube** and **Threads** into `socfeed search --platform …`.
2. Keep TikTok path, document proxy as a first-class requirement when gated.
3. Optionally add Facebook **hashtag / Watch explore** as an approximate mode with clear labeling (not true posts search).
4. Do **not** pretend Instagram/X keyword search works without auth — document as blocked until scope changes.

---

# 3. Related: post extract & comments

Those features are implemented in **socmeta**, with their own limits and blockers:

- [Post extractor](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md#1-post-extractor)
- [Comments scraper](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md#2-comments-scraper)

---

## Error model

- `status: "ok"` / `status: "fail"` per profile or discovery query.
- Bulk APIs return one object per input; one failure does not stop the batch.
- TikTok discovery gate → fail with a message pointing at `--proxy`.

## License / notices

MIT — [LICENSE](../LICENSE). Third-party attributions — [NOTICE](../NOTICE).
