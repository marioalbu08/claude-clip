---
name: clip-scout
description: Scan clipping/content-rewards sites (FARMOS, Content Rewards, Vyro, Clout Pact, any listed in clipping.json) in Chrome for active campaigns, read their rules, and create a folder with campaign.json for each new one. Use when the user types /clip-scout, optionally with a platform name or a campaign URL.
---

# /clip-scout: find campaigns and read their rules

Request: `$ARGUMENTS`

- Empty: scan every platform in `clipping.json`.
- A platform name: only that one.
- A campaign URL: read only that campaign (step 3).

## 1. Workspace

Find `clipping.json` in the current folder or above it (template: `clipping.example.json` in the repo). Campaign folders live in `campaigns/` next to it. If there is no `clipping.json`, stop and ask which sites to scan.

## 2. Scan each platform

Load the Chrome tools in one ToolSearch: tabs_context_mcp, tabs_create_mcp, navigate, get_page_text, find, read_page, computer, javascript_tool. Work in a new tab; never touch the user's tabs.

For each platform: open `explore_url`, read the list (get_page_text; scroll or open the next page if the list is paginated, up to `max_pages`, default 3). Then read each of `extra_urls` (e.g. an announcements channel) for launch times of upcoming campaigns.

- Login page or "create an account": note "needs login" for that platform and move on. Never sign up, sign in, or accept terms.
- A page that does not load after 2 tries: note it and move on.

From the list take every **active** campaign: name, URL, rate per 1,000 views, budget total and left, social platforms allowed, close date, if shown.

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

First sentence: "N new campaigns: …" or "Nothing new since <last read_at>." Then only what changed and what needs the user (login, account verification, a launch time). Note which pages could not be read first.
