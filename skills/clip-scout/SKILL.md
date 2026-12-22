---
name: clip-scout
description: Scan clipping/content-rewards sites (FARMOS, Content Rewards, Vyro, Clout Pact, any listed in clipping.json) in Chrome for active campaigns, read their rules, and create a folder with campaign.json for each new one. Use when the user types /clip-scout, optionally with a platform name or a campaign URL.
---

# /clip-scout: find campaigns and read their rules

Request: `$ARGUMENTS`

- Empty: scan every platform in `clipping.json`.
- A platform name: only that one.
- A campaign URL: read only that campaign (step 3).


## Browser, account, and reading pages (applies to every step)

- **Right browser first.** If `clipping.json` has `browser`, call list_connected_browsers, then select_browser with the `deviceId` of the entry with that name. If it is not listed, stop and say so. Then check who is logged in: on TikTok, the Studio preview or the profile link shows the username or display name; on each platform, the name in the sidebar or header. Compare with `accounts` in `clipping.json` (`tiktok`, `tiktok_display_name`, and `platform_names` {platform: name}). Wrong or unknown account: stop and say which account you see. Never post, submit, or trust "0 clips" from another account.
- **Reading:** if get_page_text returns nothing (single-page apps such as FARMOS), use javascript_tool with `document.body.innerText` split into pieces under 900 characters (longer strings come back cut). For links use `a.pathname`, not `a.href`: results with query strings get blocked.
- **Cookie banners:** decline non-essential ("Refuz", "Decline", "Reject All").
- **Campaign pages with tabs** (Brief / Rules / Materials): click each tab and read it; only the open tab is in the page text.

## 1. Workspace

Find `clipping.json` in the current folder or above it (template: `clipping.example.json` in the repo). Campaign folders live in `campaigns/` next to it. If there is no `clipping.json`, stop and ask which sites to scan.

## 2. Scan each platform

Load the Chrome tools in one ToolSearch: list_connected_browsers, select_browser, tabs_context_mcp, tabs_create_mcp, navigate, get_page_text, find, read_page, computer, javascript_tool. Work in a new tab; never touch the user's tabs.

For each platform: open `explore_url`, read the list (get_page_text; scroll or open the next page if the list is paginated, up to `max_pages`, default 3). Then read each of `extra_urls` (e.g. an announcements channel) for launch times of upcoming campaigns.

- Login page or "create an account": note "needs login" for that platform and move on. Never sign up, sign in, or accept terms.
- A page that does not load after 2 tries: note it and move on.

From the list take every **active** campaign: name, URL, rate per 1,000 views, budget total and left, social platforms allowed, close date, if shown. "Locked for new posts", "ended", or a spent budget = not active.

**Marketplaces** (platforms with `"marketplace": true`, or more than ~15 active campaigns): write every campaign as a row in `campaigns/_markets/<platform>.csv` (copy the numbers as shown, e.g. "$5.9K / $15K", and do not guess which one is paid or left). Make folders (step 3) only for campaigns that match `filters` in `clipping.json` (`languages`, `keywords`, `min_rate_per_1k`, `min_budget_left`) or that the user names.

## 3. Read each campaign

Match campaigns to existing folders by `campaign_url` in `campaigns/*/campaign.json`.

- **New campaign:** open its page and read the full rules. Create `campaigns/<platform>-<short-name>/` with:
  - `campaign.json` (fields: `campaign.example.json` in the repo). Write only what the page says; unknown fields stay `null`.
  - `rules.md`: the rules in short bullet points, with the date and time read and the URL. Keep requirements that get a clip rejected (required text, image, sound, hashtag, views at submission, source list, AI allowed or not) word for word in quotes.
  - an empty `to_post/` folder.
- **Existing campaign:** update `status`, `budget`, `read_at` in `campaign.json`. If the rules changed, add a dated line to `rules.md`.

Read only. Never join a campaign, submit, accept terms, or click anything beyond navigation and "show more".

## 4. Overview

Rewrite `campaigns/OVERVIEW.md`:

- Table of active campaigns, sorted by budget left: platform, campaign, rate/1K, paid from (views), cap per clip, budget left, closes, social platforms, blockers (verified account, required sound, needs login), folder.
- `min_payout` = rate × paid-from views / 1000, when both are known.
- Mark campaigns whose social platforms don't include any account in `clipping.json` `accounts`.
- Below: campaigns that ended or ran out since the last scan; platforms that need login; upcoming launches with the time and where it was read (times in the user's time zone from `clipping.json` `timezone`).

## Reply (in the user's language, short)

First sentence: "N new campaigns: …" or "Nothing new since <last read_at>." Next, which pages could not be read. Then only what changed and what needs the user (login, account verification, a launch time).
