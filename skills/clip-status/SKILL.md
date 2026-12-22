---
name: clip-status
description: Check the views and platform status of clips we posted for clipping campaigns (from posted.csv), estimate what each earns under the campaign's rules, and update the log. Use when the user types /clip-status, optionally with a campaign folder.
---

# /clip-status: how our posted clips are doing

Request: `$ARGUMENTS` (a campaign folder; empty = every `campaigns/*/posted.csv` under the workspace)


## Browser, account, and reading pages (applies to every step)

- **Right browser first.** If `clipping.json` has `browser`, call list_connected_browsers, then select_browser with the `deviceId` of the entry with that name. If it is not listed, stop and say so. Then check who is logged in: on TikTok, the Studio preview or the profile link shows the username or display name; on each platform, the name in the sidebar or header. Compare with `accounts` in `clipping.json` (`tiktok`, `tiktok_display_name`, and `platform_names` {platform: name}). Wrong or unknown account: stop and say which account you see. Never post, submit, or trust "0 clips" from another account.
- **Reading:** if get_page_text returns nothing (single-page apps such as FARMOS), use javascript_tool with `document.body.innerText` split into pieces under 900 characters (longer strings come back cut). For links use `a.pathname`, not `a.href`: results with query strings get blocked.
- **Cookie banners:** decline non-essential ("Refuz", "Decline", "Reject All").
- **Campaign pages with tabs** (Brief / Rules / Materials): click each tab and read it; only the open tab is in the page text.

## 1. Inputs

For each campaign folder: `posted.csv`, `campaign.json` (`pay_from_views`, `pay_cap_views`, `rate_per_1k`, `campaign_url`) and `clipping.json` above it (accounts). No `posted.csv`: skip the folder.

## 2. Read views

Load the Chrome tools in one ToolSearch: list_connected_browsers, select_browser, tabs_context_mcp, tabs_create_mcp, navigate, get_page_text, find, javascript_tool. Work in a new tab.

- **TikTok:** open the account profile once (`https://www.tiktok.com/<account>`), read views per video from the grid (`[...document.querySelectorAll('a[href*="/video/"]')].map(a => [a.href, a.innerText])`) and match by video ID. A clip not on the grid: open its link.
- **Campaign platform:** open the platform's `my_clips_url` from `clipping.json` (FARMOS: `https://farmos.ro/app/clips`) or `campaign_url`, after the account check above, read each clip's status (pending, approved, rejected and why) and the views the platform counts, if shown.

Login or "Access Denied": note it and keep going with what can be read.

## 3. Update

Add or update columns in `posted.csv`: `views`, `platform_views`, `platform_status`, `checked_at`, `est_payout`.

`est_payout` = 0 if views < `pay_from_views`, else min(views, `pay_cap_views`) × `rate_per_1k` / 1000, using platform views when shown. Label it as an estimate in the reply.

Read only: never delete, edit, or re-submit a clip.

Views per TikTok clip can also be read without the profile grid: same-origin fetch of the clip page and `"playCount":(\d+)` (see /clip-rivals).

## Reply (in the user's language, short)

First sentence: how many clips passed the threshold and the estimated total (e.g. "1 of 4 over 7,500; est. 14 EUR"). Then a short table: clip, views, platform status, est. payout. Rejected clips and their reasons first.
