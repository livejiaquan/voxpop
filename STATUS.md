# Source status

Checked from GitHub Actions at 2026-12-23 06:50 UTC. 🔑 means the source needs your own official API key and was not tested here.

| Source | Check | Result | Note |
| --- | --- | --- | --- |
| ptt | search/feed | ✅ ok |  |
| hn | search/feed | ✅ ok |  |
| lemmy | search/feed | ✅ ok |  |
| v2ex | search/feed | ✅ ok |  |
| mastodon | search/feed | ✅ ok |  |
| bluesky | search/feed | 🔑 needs_credentials | HTTP 403: access refused. Bluesky refused anonymous access; set BLUESKY_HANDLE and BLUESKY_APP_PASSWORD (an app password, not your main password) |
| youtube | search/feed | 🔑 needs_credentials | needs YOUTUBE_API_KEY |
| threads | search/feed | 🔑 needs_credentials | needs THREADS_ACCESS_TOKEN |
| dcard | search/feed | ❌ blocked | bot check page (HTTP 403, matched 'attention required! | cloudflare'); voxpop does not solve or bypass these |
| hn | thread | ✅ partial | stopped at max_comments=20 |
| ptt | thread | ✅ partial | 59 comments; returned first 20 |
| lemmy | thread | ✅ ok |  |
| v2ex | thread | ✅ partial | 163 replies; returned 20 |
| bluesky | thread | ✅ partial |  |
| lemmy | feed | ✅ ok |  |
| v2ex | search | ✅ ok |  |
| bluesky | feed | ✅ ok |  |
