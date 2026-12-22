# voxpop

[![tests](https://github.com/livejiaquan/voxpop/actions/workflows/ci.yml/badge.svg)](https://github.com/livejiaquan/voxpop/actions/workflows/ci.yml)
[![live check](https://github.com/livejiaquan/voxpop/actions/workflows/live.yml/badge.svg)](STATUS.md)

**Let your AI agent read what people are saying — without logging in, without getting banned, and without lying to you when it can't see.**

voxpop is an MCP server and CLI that gives Claude Code, Codex, Cursor or any MCP client read access to public conversations: posts **and their full comment threads**, as one reply tree, in the same shape for every platform.

> Status: early (v0.1). Which sources work *today* is checked every day from GitHub Actions: see [STATUS.md](STATUS.md).

## Why another one?

Multi-platform readers already exist. Their issue trackers say the same three things over and over:

1. **"My account got banned."** They drive your logged-in browser with your cookies.
2. **"It broke after the site changed."** Browser automation breaks every redesign.
3. **"It returned the Cloudflare page as if it were the post."** The agent then reasons about a block page.

voxpop takes the opposite trade: it only uses **public or official channels**, never your accounts, and every result carries a status so the agent knows the difference between *"nobody said anything"* and *"I couldn't look"*.

```json
{"source": "ptt", "action": "thread", "status": "ok", "via": "public_html", "count": 1, "items": [...]}
{"source": "dcard", "action": "search", "status": "blocked", "note": "bot check page (HTTP 403); voxpop does not solve or bypass these", "items": []}
```

Statuses: `ok` · `partial` · `empty` · `not_found` · `needs_credentials` · `login_required` · `blocked` · `rate_limited` · `unsupported` · `error`. Only the first three contain content.

## Sources

| Source | Search | Thread + comments | Feed | Needs |
| --- | --- | --- | --- | --- |
| PTT 批踢踢 | ✅ (per board) | ✅ 推/噓/→ | ✅ board | nothing |
| Hacker News | ✅ | ✅ full tree | ✅ front/new/ask/show | nothing |
| Bluesky | 🔑 | ✅ full tree | ✅ handle | search: a Bluesky app password (anonymous search is refused); threads and feeds: nothing |
| Mastodon | ✅ #hashtags | ✅ full tree | ✅ #tag / @user | nothing (token for full-text search) |
| YouTube | ✅ | ✅ comments + replies | | your free `YOUTUBE_API_KEY` |
| Threads | ✅ | ✅ conversation tree | | your `THREADS_ACCESS_TOKEN` (official API) |
| Dcard | 🧪 | 🧪 | 🧪 forum | nothing; often behind a bot check, reported as `blocked` |

**Not included on purpose:** Instagram, Facebook, X, Reddit, LinkedIn, Xiaohongshu. Reading them without an account isn't possible any more, and reading them with one means scraping with your cookies, getting banned, and in several cases lawsuits against tool authors. If you need them, use a paid data provider; a pluggable backend for that is on the roadmap.

## Install

```bash
# Claude Code
claude mcp add voxpop -- uvx --from git+https://github.com/livejiaquan/voxpop voxpop-mcp

# Codex: ~/.codex/config.toml
[mcp_servers.voxpop]
command = "uvx"
args = ["--from", "git+https://github.com/livejiaquan/voxpop", "voxpop-mcp"]
```

Optional keys go in the environment: `YOUTUBE_API_KEY`, `THREADS_ACCESS_TOKEN`, `BLUESKY_HANDLE` + `BLUESKY_APP_PASSWORD`, `MASTODON_INSTANCE`, `MASTODON_ACCESS_TOKEN`.

## Use

Ask your agent things like:

- "What are PTT Soft_Job people saying about 面試 this week? Read the top 3 threads."
- "Summarise the Hacker News discussion on this link and the strongest objections."
- "Compare how HN and Mastodon #mcp reacted to the new MCP spec."

Search results carry an `id`; pass `"<source>:<id>"` (e.g. `ptt:Soft_Job/M.1766300000.A.1B2`) to `voxpop_thread` to open the full thread. Long threads keep the comments closest to the post first.

Tools: `voxpop_search`, `voxpop_thread`, `voxpop_feed`, `voxpop_digest` (several sources at once), `voxpop_sources`, `voxpop_doctor` (what works from this machine right now).

CLI:

```bash
pip install git+https://github.com/livejiaquan/voxpop
voxpop feed ptt Soft_Job --md
voxpop search ptt "面試" --board Soft_Job
voxpop thread "https://news.ycombinator.com/item?id=1" --md
voxpop digest "mcp" --board Soft_Job --md
voxpop doctor
```

The CLI exits `0` when it read something (even an honest "no results") and `2` when it couldn't look, so scripts can trust it.

## Rules voxpop keeps

- Read-only. No posting, liking, following or messaging.
- No logins with your accounts, no session cookies, no CAPTCHA solving, no bot-check bypassing, no rotating proxies. (The one cookie sent is PTT's public `over18=1`, the same as clicking "I am 18" on its age notice.)
- Identifies itself in its User-Agent and waits between requests to the same site.
- Returns what the platform shows publicly, at the moment you ask. It keeps no database.

You are responsible for how you use what you read: platform terms and privacy law (e.g. GDPR, Taiwan PDPA) still apply to personal data in public posts.

## License

MIT
