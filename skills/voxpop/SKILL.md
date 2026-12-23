---
name: voxpop
description: Read what people are saying in public online discussions (Hacker News, Lemmy, PTT, V2EX, Mastodon, and YouTube / Threads / Bluesky with the user's own key) through the voxpop MCP tools. Use when the user asks what people think, how a launch / product / news item was received, what the complaints or objections are, or asks you to read a specific thread link from one of these sites.
---

# Reading public discussion with voxpop

voxpop's tools (`voxpop_search`, `voxpop_thread`, `voxpop_feed`, `voxpop_digest`, `voxpop_sources`,
`voxpop_doctor`) read public posts and their comment trees without logging in. Every result has a `status`.

## Workflow

1. **Find threads.** For a topic across platforms, call `voxpop_digest` with a short query (2–4 words, the
   way people would actually write it; use the local language for PTT and V2EX, e.g. 面試, 裁員, 推荐).
   `voxpop_digest` only includes PTT when you pass `ptt_board`. For one platform, call `voxpop_search`.
   PTT needs a board (`"Gossiping"` for general news, `"Soft_Job"`/`"Tech_Job"` for tech jobs,
   `"MobileComm"`, `"Stock"`...); V2EX and Lemmy work without one.
2. **Pick the threads worth reading:** most replies / highest score first, then the most recent.
   Two to five threads is usually enough.
3. **Read them.** Call `voxpop_thread` with the item's `ref` (or its `url`).
   Comments come breadth-first, so the top-level replies are always there even when the thread is cut.
4. **Answer with evidence.** Group what people say into a few positions, quote short lines, and link every
   quote to its post or comment `url`. Say which platforms and how many threads you read.

## Honesty rules

- Only `ok`, `partial` and `empty` mean you saw the platform. `empty` means nobody matched.
- `blocked`, `login_required`, `rate_limited`, `needs_credentials`, `unsupported` and `error` mean **you could
  not look**. Say so in the answer ("I couldn't read Dcard: it showed a bot check"); never present it as
  "nobody is talking about this".
- `partial` means the thread was cut at `max_comments`; mention it if the cut could change the picture.
- Different platforms are different crowds (HN and Lemmy lean technical; PTT is a general Taiwanese forum
  whose boards differ a lot; V2EX is mostly Chinese-speaking developers). Don't merge them into "the
  internet thinks".
- Don't build profiles of individual users. Quote what was said in public, about the topic.
