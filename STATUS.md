# Source status

Checked from GitHub Actions at 2026-12-22 02:49 UTC. 🔑 means the source needs your own official API key and was not tested here.

| Source | Check | Result | Note |
| --- | --- | --- | --- |
| ptt | search/feed | ❌ blocked | bot check page (HTTP 200, matched 'challenge-platform'); voxpop does not solve or bypass these |
| hn | search/feed | ✅ ok |  |
| bluesky | search/feed | 🔑 needs_credentials | HTTP 403: access refused. Bluesky refused anonymous access; set BLUESKY_HANDLE and BLUESKY_APP_PASSWORD (an app password, not your main password) |
| mastodon | search/feed | ✅ ok |  |
| youtube | search/feed | 🔑 needs_credentials | needs YOUTUBE_API_KEY |
| threads | search/feed | 🔑 needs_credentials | needs THREADS_ACCESS_TOKEN |
| dcard | search/feed | ❌ blocked | bot check page (HTTP 403, matched 'challenge-platform'); voxpop does not solve or bypass these |
| hn | thread | ✅ partial | stopped at max_comments=20 |
