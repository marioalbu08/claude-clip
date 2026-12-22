---
name: clip-rivals
description: Look at competing clips for a clipping campaign in Chrome (campaign hashtag on TikTok/Instagram, the platform's leaderboard), record their views and post times, and summarize what the clips that passed the pay threshold have in common versus ours. Use when the user types /clip-rivals with a campaign folder.
---

# /clip-rivals: what the competition posts and what works

Request: `$ARGUMENTS` (a campaign folder, e.g. `campaigns/vyro-acme-podcast`; optional number = how many clips to collect, default 30)


## Browser, account, and reading pages (applies to every step)

- **Right browser first.** If `clipping.json` has `browser`, call list_connected_browsers, then select_browser with the `deviceId` of the entry with that name. If it is not listed, stop and say so. Then check who is logged in: on TikTok, the Studio preview or the profile link shows the username or display name; on each platform, the name in the sidebar or header. Compare with `accounts` in `clipping.json` (`tiktok`, `tiktok_display_name`, and `platform_names` {platform: name}). Wrong or unknown account: stop and say which account you see. Never post, submit, or trust "0 clips" from another account.
- **Reading:** if get_page_text returns nothing (single-page apps such as FARMOS), use javascript_tool with `document.body.innerText` split into pieces under 900 characters (longer strings come back cut). For links use `a.pathname`, not `a.href`: results with query strings get blocked.
- **Cookie banners:** decline non-essential ("Refuz", "Decline", "Reject All").
- **Campaign pages with tabs** (Brief / Rules / Materials): click each tab and read it; only the open tab is in the page text.

## 1. Inputs

Read `campaign.json` (hashtags, social platforms, `pay_from_views`, `rate_per_1k`) in the folder, `clipping.json` above it (our accounts), and `posted.csv` if it exists (our clips). No hashtag in `campaign.json`: stop and ask for one.

## 2. Collect clips

Load the Chrome tools in one ToolSearch: list_connected_browsers, select_browser, tabs_context_mcp, tabs_create_mcp, navigate, get_page_text, find, read_page, computer, javascript_tool. Work in a new tab.

Sources, in this order, as far as the campaign allows:

1. **The campaign page:** a leaderboard, top clips, or submissions list, if the platform shows one.
2. **TikTok:** `https://www.tiktok.com/tag/<hashtag without #>`, then `https://www.tiktok.com/search/video?q=%23<hashtag>`. The tag grid shows no views. Scroll it a few times, collect `a.pathname` of every `a[href*="/video/"]`, then read each clip's views, length, and caption from its page with a same-origin fetch (6 at a time):

   ```js
   const h = await (await fetch(path, {credentials: 'include'})).text();
   // "playCount":(\d+)  "duration":(\d+)  "desc":"..."
   ```

   The tag page is a **sample**: it misses clips (on 2026-12-20 our own tagged clips were not in it). Say so in `rivals.md`.
3. **Instagram** (only if allowed by the campaign): `https://www.instagram.com/explore/tags/<hashtag>/`.

"Access Denied", login or captcha: note it for that source and go to the next. Never solve a captcha, never log in.

For each clip: link, account, views, caption. Post time for TikTok:

```
python ~/.claude/skills/clip-rivals/scripts/tiktok_date.py <link> [<link> ...]
```

Skip clips posted before the campaign started (`started_at` in `campaign.json`, if known). Our own accounts are rivals too, but mark them `ours`.

## 3. Look closely

Open the top 5 by views and 3 from the bottom. For each, a screenshot at the start, and note: length, hook (first on-screen text and first spoken line), title style, where the required branding sits and how big, subtitles style, which source moment (episode/topic) it uses.

Read only: no likes, follows, comments, saves, or shares.

## 4. Write

- `rivals.csv`: `checked_at,source,account,link,posted_at,views,caption,ours` (append; one row per clip per check).
- `rivals.md` (rewrite):
  - Counts: clips found, accounts, how many passed `pay_from_views`, median views. Say N every time; with fewer than 10 clips over the threshold, call any pattern a guess.
  - What the clips over the threshold share and the ones under it don't (topic, hook, length, branding size and place, title). Only differences seen in the clips you opened.
  - Our clips (from `posted.csv` and rows marked `ours`) against those: what differs.
  - Saturation: clips per day since launch and budget left, if known.

## Reply (in the user's language, short)

First sentence: how many rival clips and how many passed the threshold (e.g. "31 clips, 4 over 7,500 views"). Then the 2–3 clearest differences from ours and which sources could not be read.
