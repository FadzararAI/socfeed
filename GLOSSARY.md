# socfeed

socfeed lists public posts from a Profile and finds posts by Keyword Search or Hashtag. Post metrics and Comment Threads belong to socmeta.

## Language

**Profile**:
A public account page identified by a URL or `@handle`.
_Avoid_: user page, channel page (except when you mean a YouTube channel tab)

**Feed**:
The list of recent public Posts from one Profile.
_Avoid_: timeline scrape, wall dump

**Post**:
One public item on a platform (video, short, status, reel, or thread item).
_Avoid_: content piece, media object

**Enrich**:
A second pass that calls socmeta on each Post URL to fill full engagement fields.
_Avoid_: deep scrape, full hydrate

**Keyword Search**:
Finding Posts by free text on a platform search surface.
_Avoid_: SERP scrape, query crawl

**Hashtag**:
Finding Posts by a tag name (with or without `#`).
_Avoid_: challenge scrape (TikTok-only jargon in user docs)

**Discovery**:
Keyword Search or Hashtag taken together.
_Avoid_: mining, harvesting

**Blocker**:
A known condition that stops or weakens a feature until something outside the current design changes.
_Avoid_: challenge (unless you mean a TikTok anti-bot page), limitation (use Limit for hard caps)

**Limit**:
A hard or soft cap on how many rows you can get without login.
_Avoid_: constraint, restriction (in this doc)

**Residential Proxy**:
An HTTP(S) proxy whose exit looks like a home network. TikTok Discovery often needs this.
_Avoid_: VPN (unless you mean a VPN product)

**Status**:
Per-request result: `ok` when a row is produced, `fail` when that input stops with an `error`.
_Avoid_: success/error as prose synonyms for these fields
