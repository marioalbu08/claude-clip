# clipping-kit

Claude Code skills for clipping campaigns (FARMOS.ro, Content Rewards, Vyro, Clout Pact, any site you list). They work in your own logged-in Chrome through the Claude in Chrome extension: no API, no exported cookies.

| Skill | What it does |
|---|---|
| `/clip-scout` | Scans the sites in `clipping.json` for active campaigns, reads their rules, creates `campaigns/<platform>-<name>/campaign.json` + `rules.md`, writes `campaigns/OVERVIEW.md`. |
| `/clip-rivals <folder>` | Collects competing clips (campaign hashtag on TikTok/Instagram, platform leaderboard), their views and post times, and writes what the clips over the pay threshold do differently from ours. |
| `/post-clip <folder>` | Posts the next clip from `to_post/` to TikTok (TikTok Studio), sets caption, hashtags and the branded-content label, submits the link on the campaign page, logs it in `posted.csv`. |
| `/clip-status [folder]` | Reads views and platform status of our posted clips and estimates payout under the campaign's rules. |

**Status (2026-12-20):** tested once on FARMOS, Clout Pact, Content Rewards, Vyro and TikTok: `/clip-scout`, `/clip-rivals` and `/clip-status` ran end to end (read only); `/post-clip` ran up to the Post button and was discarded, so posting and submitting are still untested. Fixes from that run are in the skills.

## Layout of a workspace

```
clipping.json                  # sites to scan, your accounts, ffmpeg path
campaigns/
  OVERVIEW.md                  # written by /clip-scout
  farmos-nbi/
    campaign.json              # rules as data (template: campaign.example.json)
    rules.md                   # rules as read, with date
    to_post/3 title.mp4        # clips ready to post, numbered
    posted.csv                 # our clips (/post-clip, /clip-status)
    rivals.csv, rivals.md      # competition (/clip-rivals)
```

## Requirements

- Claude Code with the Claude in Chrome extension, logged in to TikTok and the campaign sites.
- Python 3 and ffmpeg (path in `clipping.json`).

## Install

```bash
./install.sh        # copies skills/* into ~/.claude/skills/
```

Then copy `clipping.example.json` to your workspace as `clipping.json` and edit it.

## Limits

- The skills only read pages, except `/post-clip`, which posts and submits. None of them signs up, logs in, joins a campaign, accepts terms, solves captchas, or likes/follows/comments.
- Automated posting from a browser may break TikTok's terms. The risk of reduced reach on a new account is not measured.
- Site layouts change. The skills find elements by their text, not by selectors.
- `/post-clip` posts to TikTok only.

## License

MIT
