---
name: post-clip
description: Post a clip to TikTok from Chrome (TikTok Studio) and submit the link to any clipping campaign platform (FARMOS, Content Rewards, Vyro...). Use when the user types /post-clip with a video file or a campaign folder (e.g. "/post-clip campaigns/vyro-acme-podcast" = the next clip not yet posted).
---

# /post-clip: clip → TikTok → campaign platform

Request: `$ARGUMENTS`

Running the command is the user's request to post. With `--dry-run` in the request: do steps 0–4 up to the screenshot, then click "Discard" and confirm, and skip steps 5–7. Do not ask "should I post?". Stop only where the steps below say so.


## Browser, account, and reading pages (applies to every step)

- **Right browser first.** If `clipping.json` has `browser`, call list_connected_browsers, then select_browser with the `deviceId` of the entry with that name. If it is not listed, stop and say so. Then check who is logged in: on TikTok, the Studio preview or the profile link shows the username or display name; on each platform, the name in the sidebar or header. Compare with `accounts` in `clipping.json` (`tiktok`, `tiktok_display_name`, and `platform_names` {platform: name}). Wrong or unknown account: stop and say which account you see. Never post, submit, or trust "0 clips" from another account.
- **Reading:** if get_page_text returns nothing (single-page apps such as FARMOS), use javascript_tool with `document.body.innerText` split into pieces under 900 characters (longer strings come back cut). For links use `a.pathname`, not `a.href`: results with query strings get blocked.
- **Cookie banners:** decline non-essential ("Refuz", "Decline", "Reject All").
- **Campaign pages with tabs** (Brief / Rules / Materials): click each tab and read it; only the open tab is in the page text.

## 0. What to post

- Argument is an **.mp4 file**: post that file.
- Argument is a **folder**: take the first `.mp4` from `<folder>/to_post/` (or `de_postat/`, or the folder itself if neither exists), ordered by the number at the start of the file name, that is not listed in `posted.csv`.
- A number after the folder (e.g. "/post-clip campaigns/vyro-acme-podcast 3") = post that many clips one after another, running steps 3–7 for each.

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

Chrome (load in one ToolSearch: list_connected_browsers, select_browser, tabs_context_mcp, tabs_create_mcp, navigate, find, read_page, get_page_text, javascript_tool, computer, file_upload). Work in a new tab; never touch the user's tabs.

Open `campaign_url`, read the remaining budget and status. If it has ended, the budget is 0, or it asks for login: **stop before posting** and report what you read.

Also check that the platform can accept the clip from this account: many platforms only accept clips from a social account you added and verified on the platform (FARMOS: "Conturi sociale"; the submit form says "Ai nevoie de un cont TikTok verificat" and its button stays disabled). No verified TikTok account there: **stop before posting** and tell the user to add and verify it. Verifying means a code in the TikTok bio. Do it only if the user asks you to: TikTok profile -> Edit profile -> Bio -> add the code (keep the existing text) -> Save, then press the platform's "Verify". The TikTok profile page may keep showing the old bio for a while; press "Verify" anyway before retrying. Afterwards the code can be removed from the bio.

## 4. TikTok Studio

1. `https://www.tiktok.com/tiktokstudio/upload`. If you land on a login page, or the logged-in account (see the account check above; the preview on the right shows the display name) is not `accounts.tiktok` / `accounts.tiktok_display_name`: stop before uploading.
2. `find` the hidden "file input" (not the button: clicking it opens the native file picker) → `file_upload` with `path`.
3. Wait for the upload to finish ("Uploaded" under the file name). Popups: "Turn on automatic content checks?" → **Cancel** (it is an account setting); "New editing features" → "Got it".
4. Caption: click the description field, Ctrl+A, type the caption. After each hashtag a suggestion list appears: close it with Escape, do not pick from it.
5. "Show more"/"Arată mai multe". If `branded_content` is true: toggle "Disclose post content"/"Dezvăluie conținutul postării" → tick "Branded content"/"Conținut de brand". Posting with it means agreeing to TikTok's Branded Content Policy: do it only if `clipping.json` has `"branded_content_policy_ok": true` (set by the user); otherwise stop and ask. If `comments_off` is true in `campaign.json`: untick "Allow users to: Comment". Leave all other settings as they are.
6. Screenshot before publishing: check caption, branded label, account. Then "Post"/"Postează".
   If TikTok is still running its content check, it asks "Continue to post?"/"Continui către postare?": choose "Post now"/"Postează acum".
   The post shows "Content under review"/"Conținut în curs de verificare" and "Only me" for a few minutes, then turns public.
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
