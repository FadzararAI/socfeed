# socfeed — capabilities, metrics, and limitations

`socfeed` lists **recent public posts from a profile**, and (partially) **discovers posts by keyword / hashtag**. Single-post metrics and comment threads live in [`socmeta`](https://github.com/FadzararAI/socmeta).

No login is used. Where a surface is login-walled or IP-gated, this document states the blocker, why it happens, and what would be required to make it work.

---

## Scope at a glance

| Capability | Status | Platforms |
|------------|--------|-----------|
| Profile → recent posts | **Working** | YouTube, TikTok, X, Instagram, Facebook, Threads |
| Bulk profile URLs | **Working** | Same |
| Optional per-post enrich via socmeta | **Working** | Same (`--enrich` / `enrich=True`) |
| Keyword search | **Partial** | TikTok CLI present but often IP-gated; YouTube & Threads proven in probes, not wired to CLI yet; IG / X / FB posts-search blocked or incomplete |
| Hashtag / tag feeds | **Partial** | TikTok CLI present but often IP-gated; Facebook hashtag/Watch explore works as a weak substitute; others not in CLI |

---

## Profile feeds (working)

### Workflow

```
profile URL / @handle → platform feed
                      → optional --enrich (socmeta.extract per post URL)
```

### Feed sources

| Platform | Source | Typical depth / notes |
|----------|--------|------------------------|
| YouTube | `/videos` (default), `/shorts`, or `both` | `--content videos\|shorts\|both`; missing Shorts tab → empty list + note, not a hard fail |
| TikTok | yt-dlp user playlist | Subject to yt-dlp/TikTok extractor health |
| X | FixTweet profile statuses | Replies and reposts **excluded by default**; opt in with flags |
| Instagram | Public profile grid | About **~12** posts logged out; no deep pagination without login |
| Facebook | Timeline GraphQL (posts + reels) | Numeric `profile.php?id=` profiles use alternate tabs; soft limits apply |
| Threads | Public profile posts | Roughly up to ~**200** newest posts logged out; then the list ends |

### Metrics on each post

When **not** enriching, fields are whatever the feed embed provides (often URL, id, caption snippet, and partial counts).

With **`--enrich`**, each post is re-fetched through `socmeta` for the shared schema:

`platform`, `url`, `id`, `username`, `display_name`, `caption`, `likes`, `comments`, `reposts`, `shares`, `bookmarks`, `views`, `followers`, `post_date`, `status`, …

See [socmeta field coverage](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md) for per-platform metric availability.

### Parameters

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `refs` | required | One or more profile URLs or `@handles` |
| `--platform` | auto from URL | Required for bare `@handle` |
| `--limit` | `12` | Max posts (YouTube `both` = per tab) |
| `--enrich` | off | Full metrics via socmeta (extra HTTP per post) |
| `--include-replies` | off | **X** — keep reply / thread-continuation statuses |
| `--include-reposts` | off | **X** — keep retweets of other accounts |
| `--content` | `videos` | **YouTube** — `videos` · `shorts` · `both` |
| `--cookies-from-browser` / `--cookiefile` | none | Passed through to yt-dlp-backed paths |
| `-v` | off | Verbose extractor logs |

### Limitations (profile feeds)

| Limit | Why |
|-------|-----|
| Instagram ~12 posts | Logged-out profile HTML only embeds the first grid page; cursors need a logged-in app/web session |
| Threads ceiling ~200 | Logged-out GraphQL pagination stops; older history is not served anonymously |
| X defaults hide replies/reposts | Deliberate product choice for “posts only”; use flags to opt in |
| Enrich multiplies cost | Each post becomes a full socmeta extract — slower and easier to rate-limit |
| Soft rate limits | Sequential bulk is safer; aggressive parallelism can trip CDN/WAF empty responses |
| yt-dlp TikTok user lists | Upstream TikTok extractors are intermittently marked broken; feeds may fail until yt-dlp recovers |

---

## Discovery: keyword search & hashtags

Discovery is the hardest surface: platforms either require login, sign every listing request, or score datacenter IPs and return **HTTP 200 with an empty body**.

### Implemented in CLI today

```bash
pip install 'socfeed[search]'
playwright install chromium

socfeed search <keyword…>  --platform tiktok [--sort …] [--posted …] [--proxy …]
socfeed hashtag <tag…>     --platform tiktok [--sort …] [--posted …] [--proxy …]
```

| Parameter | Values | Meaning |
|-----------|--------|---------|
| `--sort` | `relevant` (default), `likes`, `newest` | Ranking preference |
| `--posted` | `all`, `day` (24h), `week`, `month`, `quarter`, `halfyear` | Recency window |
| `--limit` | default `20` | Max posts returned |
| `--proxy` | URL | Playwright proxy (use **residential** if gated) |
| `--headed` | flag | Show the browser (sometimes helps bot checks) |

**TikTok mapping:** search passes `sort_type` + `publish_time` into the public search URL; hashtag pages have no stable server-side time filter, so `--posted` is applied client-side after capture.

### Platform status (discovery)

#### TikTok — CLI present, often IP-gated

| | |
|--|--|
| **What works in principle** | Keyword search and hashtag (`/tag/…`) via Playwright capture of signed `item_list` / `search` XHRs. Native day/week-style windows on search. |
| **What fails here** | Many datacenter / cloud IPs get empty listing responses (`tt_orcas_res: 1`) even when the page itself signs `X-Bogus` / `X-Gnarly`. For You / recommend may still work on the same IP. |
| **Why** | TikTok applies endpoint-specific anti-bot scoring. Search and hashtag feeds are stricter than FYP. Missing signatures are *not* the only issue — a “correct” browser session can still be gated by IP reputation. |
| **What it needs to work** | A **residential** (or otherwise clean) egress: `--proxy http://user:pass@host:port`, or running from a residential network. Optional headed mode. Login cookies are *not* required for public tags/search when the IP is trusted. |

#### YouTube — works (not yet in `socfeed search` CLI)

| | |
|--|--|
| **What works** | Guest innertube `youtubei/v1/search` and yt-dlp `ytsearchN:query`. Filters such as **today**, **this week**, and **upload date** return real `gta6` results without login. |
| **Why it works** | YouTube still serves a full anonymous search API to ordinary web clients. |
| **What’s needed for CLI** | Wire `socfeed search --platform youtube` (and map `--posted` / `--sort` onto innertube `params`). No proxy required in normal conditions. |
| **Limits** | Soft quotas; results are ranked/filtered by Google; “today” is YouTube’s notion of recency, not a hard timestamp predicate on our side. |

#### Threads — works (not yet in `socfeed search` CLI)

| | |
|--|--|
| **What works** | Logged-out `/search?q=…&serp_type=default|recent` embedded JSON (~**18–24** posts). Proven for `gta6` with no proxy. |
| **Why** | Threads still SSR/embeds one search page for anonymous visitors. |
| **What’s needed for CLI** | Expose `socfeed search --platform threads` using the vendored scraper (`serp_type` → `--sort relevant|newest`). Client-side `--posted` filter only (no native 24h API). |
| **Limits** | **No second page** (`has_next_page` false). Re-querying reshuffles a small sample. Official Meta Keyword Search API needs app review + `threads_keyword_search` and is out of scope for this no-login design. |

#### Facebook — partial public surfaces; posts search blocked

| | |
|--|--|
| **Blocked** | `/search/posts/?q=…` often returns empty/404 for logged-out clients on restricted egress. |
| **Weaker substitutes that still load** | `/hashtag/<tag>` and `/watch/explore/<query>` can return public posts/reels (e.g. `gta6`), without a clean native 24h control. |
| **Why** | Meta tightened anonymous SERP GraphQL; hashtag/Watch explore remain marketing/discovery pages with thinner guarantees. |
| **What it needs** | Either residential IP + reverse‑engineered search GraphQL docs that still answer logged out, **or** accept hashtag/Watch as approximate discovery, **or** a logged-in session (out of scope). Date windows must be enforced client-side and will be incomplete. |

#### Instagram — largely login-walled

| | |
|--|--|
| **Blocked** | Keyword search UI and GraphQL (`/explore/search/…`) redirect or require an authenticated viewer. Hashtag “recent” is commonly login-only; logged-out tag pages expose a small **Top** mix only. |
| **Why** | Meta moved search behind `xdt_viewer` / session checks in 2025–2026; anonymous SERP is no longer a stable public API. |
| **What it needs** | A real Instagram session (cookies) and ongoing maintenance against anti-bot challenges — deliberately out of scope for no-login `socfeed`. Third-party “popular reels” pages may offer a tiny anonymous batch (~12) without true keyword+day filters. |

#### X — login-walled for search

| | |
|--|--|
| **Blocked** | `x.com/search` redirects to login. Guest search endpoints 404. FixTweet has profile/conversation APIs but **no search**. Public Nitter-style mirrors are largely offline or captcha-gated. |
| **Why** | X deprecated anonymous search after API commercialization; remaining guest tokens do not expose a supported search product. |
| **What it needs** | An authenticated X account (cookie or API bearer with search scope), or a maintained third-party mirror — all outside the current no-login design. Profile timelines via FixTweet remain available for **known handles**, not keyword discovery. |

---

## Error model

- Profile / discovery results use `status: "ok"` or `status: "fail"`.
- Bulk helpers return one result object per input; one failure does not abort the batch.
- TikTok discovery failures from empty listing XHRs include an explicit **IP gate** message and suggest `--proxy`.

---

## Design stance

1. **No login** for core paths — private and friends-only content will not appear.
2. **Honest empties** — prefer `status: fail` + reason over silently returning zero posts when the platform gated us.
3. **Residential egress** is part of the operational story for TikTok (and sometimes Facebook) discovery, not a code bug by itself.
4. **socmeta vs socfeed** — post/comments vs profile/discovery stay separate so each runtime stays focused.

---

## Related

- [socmeta CAPABILITIES](https://github.com/FadzararAI/socmeta/blob/main/docs/CAPABILITIES.md)
- [NOTICE](../NOTICE)
