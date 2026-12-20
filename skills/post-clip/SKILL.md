---
name: post-clip
description: Post a clip to TikTok from Chrome (TikTok Studio) and submit the link to any clipping campaign platform (FARMOS, Content Rewards, Vyro...). Use when the user types /post-clip with a video file or a campaign folder (e.g. "/post-clip campaigns/farmos-nbi" = the next clip not yet posted).
---

# /post-clip: clip → TikTok → campaign platform

Request: `$ARGUMENTS`

Running the command is the user's request to post. Do not ask "should I post?". Stop only where the steps below say so.

## 0. What to post

- Argument is an **.mp4 file**: post that file.
- Argument is a **folder**: take the first `.mp4` from `<folder>/to_post/` (or `de_postat/`, or the folder itself if neither exists), ordered by the number at the start of the file name, that is not listed in `posted.csv`.
- A number after the folder (e.g. "/post-clip campaigns/farmos-nbi 3") = post that many clips one after another, running steps 3–7 for each.

## 1. Config

Read `campaign.json` in the clip's folder or the folders above it, and `clipping.json` above that (templates in the repo). Campaign values win over workspace values. If there is no `campaign.json`, stop and ask for: campaign URL, hashtags, whether it is branded content (or run /clip-scout on the campaign URL).

Used: `campaign_url`, `social_platforms`, `hashtags`, `branded_content`, `duration` [min, max], `max_views_at_submit`, `captions` {file name: caption}, `required` (things the clip must contain); from `clipping.json`: `accounts.tiktok`, `ffmpeg`. Log: `posted.csv` next to `campaign.json`.

If `social_platforms` is set and does not include TikTok: stop (this skill posts to TikTok only). If `required` lists something the clip may lack (image, text, sound), check the frame from step 2 for it; if it is missing, do not post that clip.

## 2. Prepare (local)

```
python ~/.claude/skills/post-clip/scripts/prep.py "<clip>" --ffmpeg "<ffmpeg from config>" --min-s <min> --max-s <max>
```

- Exit code 1 or non-empty `errors`: do not post the clip, say why, move to the next one.
- `path` in the JSON is the file to upload (the Chrome upload tool takes files under 10 MB).
- **Caption:** `captions[file name]` if present; otherwise Read the `frame` .jpg and use the text in the white title box at the top, keeping diacritics. If there is no title box, write a short question from what is shown or said; no misleading titles. Append the hashtags from the config.

## 3. Is the campaign still active?

Chrome (load in one ToolSearch: tabs_context_mcp, tabs_create_mcp, navigate, find, read_page, get_page_text, computer, file_upload). Work in a new tab; never touch the user's tabs.

Open `campaign_url`, read the remaining budget and status. If it has ended, the budget is 0, or it asks for login: **stop before posting** and report what you read.

## 4. TikTok Studio

1. `https://www.tiktok.com/tiktokstudio/upload`. If you land on a login page or on an account other than `accounts.tiktok`: stop.
2. `find` the hidden "file input" (not the button: clicking it opens the native file picker) → `file_upload` with `path`.
3. Wait for the upload to finish (progress disappears, preview shows).
4. Caption: click the description field, Ctrl+A, type the caption. After each hashtag a suggestion list appears: close it with Escape, do not pick from it.
5. If `branded_content` is true: "Show more"/"Arată mai multe" → toggle "Disclose post content"/"Dezvăluie conținutul postării" → tick "Branded content"/"Conținut de brand". Leave all other settings as they are.
6. Screenshot before publishing: check caption, branded label, account. Then "Post"/"Publică".
7. If a content or copyright warning appears: do not bypass it; stop and quote it.

## 5. The link

`https://www.tiktok.com/tiktokstudio/content` (or the profile `https://www.tiktok.com/<accounts.tiktok>`): the newest clip, with the caption you set. Take its link `https://www.tiktok.com/@<account>/video/<id>`. If not found after 2 tries, stop: the clip is posted but not submitted; say that first.

## 6. Submit to the platform

Do it right away: some platforms reject a clip that already has views at submission (`max_views_at_submit`, e.g. 2,000 on FARMOS).

On `campaign_url`: the submit-clip button, paste the link, pick the TikTok account/platform if asked, submit. Read the confirmation message. Fill the form only with the clip link and the choices it requires; type nothing else.

## 7. Log

Append a row to `posted.csv` (create it with the header if missing):

```
date,file,caption,link,submitted
2026-12-20 14:05,3 example.mp4,"Caption",https://www.tiktok.com/@x/video/123,yes
```

`submitted` = `yes`, `no` or `error: <what>`.

## Rules

- Only the steps above: no comments, likes, follows, account-setting changes, promotion or boost.
- A step that fails twice: stop and report what was done up to that point.
- Never delete posted clips.

## Reply (in the user's language, short)

First sentence: "Posted and submitted: <link>" or what failed (e.g. "Posted, NOT SUBMITTED: <link>"). Then any prep warnings (compression, format). Nothing else.
