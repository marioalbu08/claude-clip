---
name: clip-status
description: Check the views and platform status of clips we posted for clipping campaigns (from posted.csv), estimate what each earns under the campaign's rules, and update the log. Use when the user types /clip-status, optionally with a campaign folder.
---

# /clip-status: how our posted clips are doing

Request: `$ARGUMENTS` (a campaign folder; empty = every `campaigns/*/posted.csv` under the workspace)

## 1. Inputs

For each campaign folder: `posted.csv`, `campaign.json` (`pay_from_views`, `pay_cap_views`, `rate_per_1k`, `campaign_url`) and `clipping.json` above it (accounts). No `posted.csv`: skip the folder.

## 2. Read views

Load the Chrome tools in one ToolSearch: tabs_context_mcp, tabs_create_mcp, navigate, get_page_text, find, javascript_tool. Work in a new tab.

- **TikTok:** open the account profile once (`https://www.tiktok.com/<account>`), read views per video from the grid (`[...document.querySelectorAll('a[href*="/video/"]')].map(a => [a.href, a.innerText])`) and match by video ID. A clip not on the grid: open its link.
- **Campaign platform:** open `campaign_url` or the platform's "my clips"/submissions page, read each clip's status (pending, approved, rejected and why) and the views the platform counts, if shown.

Login or "Access Denied": note it and keep going with what can be read.

## 3. Update

Add or update columns in `posted.csv`: `views`, `platform_views`, `platform_status`, `checked_at`, `est_payout`.

`est_payout` = 0 if views < `pay_from_views`, else min(views, `pay_cap_views`) × `rate_per_1k` / 1000, using platform views when shown. Label it as an estimate in the reply.

Read only: never delete, edit, or re-submit a clip.

## Reply (in the user's language, short)

First sentence: how many clips passed the threshold and the estimated total (e.g. "1 of 4 over 7,500; est. 14 EUR"). Then a short table: clip, views, platform status, est. payout. Rejected clips and their reasons first.
