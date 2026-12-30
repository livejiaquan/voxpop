# Source status

Checked from GitHub Actions at 2026-12-30 10:45 UTC. 🔑 means the source needs your own official API key and was not tested here.

| Source | Check | Result | Note |
| --- | --- | --- | --- |
| ptt | search/feed | ✅ ok |  |
| hn | search/feed | ✅ ok |  |
| lemmy | search/feed | ✅ ok |  |
| v2ex | search/feed | ✅ ok |  |
| mastodon | search/feed | ✅ ok |  |
| bluesky | search/feed | ✅ ok | threads and profiles work; search needs BLUESKY_HANDLE + BLUESKY_APP_PASSWORD |
| youtube | search/feed | 🔑 needs_credentials | needs YOUTUBE_API_KEY |
| threads | search/feed | 🔑 needs_credentials | needs THREADS_ACCESS_TOKEN |
| dcard | search/feed | ❌ blocked | bot check page (HTTP 403, matched 'attention required! | cloudflare'); voxpop does not solve or bypass these |
| hn | thread | ✅ partial | stopped at max_comments=20 |
| ptt | thread | ❌ blocked | bot check page (HTTP 200, matched 'challenge-platform'); voxpop does not solve or bypass these |
| lemmy | thread | ❌ unsupported | not a Lemmy post: https://quokk.au/c/world/p/1525438/meta-ai-chief-calls-humans-retards-says-ai-will-hollow-out-economy |
| v2ex | thread | ✅ partial | 194 replies; returned 20 |
| bluesky | thread | ✅ partial | stopped at max_comments=20 |
| lemmy | feed | ✅ ok |  |
| v2ex | search | ✅ ok |  |
| bluesky | feed | ✅ ok |  |
