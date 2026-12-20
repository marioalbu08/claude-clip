---
name: clip-make
description: Make clips for a clipping campaign from its allowed sources (YouTube, Instagram reels, local videos) - pick the moments that fit the campaign and the competition, cut them 9:16 with captions, put the campaign's required image and text on them, and leave them in to_post/. Use when the user types /clip-make with a campaign folder.
---

# /clip-make: campaign sources -> ready-to-post clips

Request: `$ARGUMENTS` (a campaign folder, e.g. `campaigns/vyro-acme-podcast`; optional number = how many clips, default 1 = a sample)

## 0. Setup check

- `clipping.json` (workspace) has `clipper_dir`: the folder where the user cloned
  [youtube-heatmap-clipper](https://github.com/naufaljct48/youtube-heatmap-clipper) and created its `venv`
  (see the README of this kit). Run every script below with that venv's Python, from the workspace folder,
  with the environment variables `CLIPPER_DIR=<clipper_dir>` and `PYTHONUTF8=1`. Scripts: `~/.claude/skills/clip-make/scripts/`.
- No `clipper_dir`, or its venv is missing: stop and point the user to the README install steps. Do not install anything yourself.
- Non-YouTube sources need faster-whisper in that venv (`pip install whisper-ctranslate2`). Missing: say so, ask before installing.

## 1. Inputs

Read `campaign.json`: `sources`, `required` (image, approved texts), `duration` [min, max], `hashtags`, `campaign_url`.
Read `rivals.csv` if present (run `/clip-rivals` first when the campaign has many clippers).

**Check the source list is still current.** Open `campaign_url` in Chrome (Claude in Chrome; reading pages: same rules as in `/clip-scout`)
and compare its materials list with `sources`. Campaigns change it: clips from a source that left the list get rejected.
Update `sources` in `campaign.json` and use only what is listed now.

## 2. Transcripts

- **YouTube:** `hd.py <ID> --top 15` -> `clips/_candidates/<ID>.json` (sentences with times, candidates, heatmap if the video has one). Downloads no video.
  `HTTP Error 429: Too Many Requests`: YouTube is rate-limiting; skip that source for now and say so (retry later, not in a loop).
- **Instagram / TikTok / direct links:** download into `<campaign>/src/` with the venv's yt-dlp
  (`python -m yt_dlp -o "%(id)s.%(ext)s" <url>`), then `transcribe.py <file>...` -> `<file>.words.json`.
  A download that asks for login: note it and skip that source; never log in or export cookies.

## 3. Pick moments

Read the transcripts yourself. Score each possible clip 1-5 on:

1. **Hook:** the first 3 seconds make a viewer stop (a surprising fact, a number, a conflict, a question someone actually asks).
2. **Stands alone:** understandable without what came before.
3. **Story, not opinion:** something that happened (a client, a deal, a loss, a year) beats a general view.
4. **Concrete number:** money, time, count, percent.
5. **Payoff:** ends on the point, not mid-thought.

Length inside `duration`; aim for 25-45 s unless the moment is complete sooner.

**Against the competition:** for each candidate, look in `rivals.csv` captions for the same numbers, names or topic (match whole numbers like "33.000", not 2-digit ones: those hit view counts and durations).
Already clipped by others: skip it, unless those clips passed the pay threshold (then say so, and let the user decide).

**Titles:** only what is said in the clip, no exaggeration, no claims the speaker did not make
(most campaigns reject misleading titles). Keep the speaker's own numbers ("6-7 months", not "7 months").

Show the user the top 3: source, time span, the text, score, title, and the rival clips on the same moment if any.
The user picks. Without an answer, take the best one for the sample.

## 4. Render

Required image and text: from `required` in `campaign.json` (download the image next to `campaign.json` if needed).
Pick one approved text **without emoji** if there is one (the font has no emoji; they show as boxes).

- YouTube: `make.py <ID> --sents A-B` (sentence numbers from the candidates file) or `--span start-end`,
  plus `--viral --brand-small --brand-image <img> --brand-text "<text>" --title "1=<title>"`, and `--fix "wrong=>right"` for caption errors.
- Local file: `make_local.py <file> --span start-end` with the same brand and title options.
  If the source already has captions burned into the picture, add `--no-subs`.

## 5. Check before handing over

Extract frames at 1 s and in the middle (`ffmpeg -ss <t> -i <clip> -frames:v 1 -vf scale=540:-2 <jpg>`) and Read them:
title readable, required image and text present, no face covered, no captions on top of the source's own captions,
no misspelled words in the captions you can see. Fix and re-render if not.

Copy the clip to `<campaign>/to_post/<next number> <short name>.mp4` and add its caption (title + hashtags)
to `captions` in `campaign.json`.

**Sample first:** with no number in the request, make one clip, open it for the user, and wait for their ok
before making more in the same style.

## Reply (in the user's language, short)

First sentence: the clip path and length, or what failed. Then: the moment and why it was picked, rival clips on the same moment, anything you could not check.
