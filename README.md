# claude-clip

![claude-clip in Claude Code: /clip-scout finds campaigns, /clip-make cuts the clips](docs/demo.gif)

<sub>Replay of a real run (December 2026), rendered.</sub>

**Let Claude do the clipping for you.** Find campaigns, check what the competition posts, cut the clips, put the campaign's branding on them, post to TikTok, submit, and track the payout, all from Claude Code.

- **No paid clipping app.** You pay for no subscription other than the Claude plan you already have.
- **No API keys, no cloud.** Everything runs on your computer, in your own logged-in Chrome (Claude in Chrome extension), with free open-source tools: [youtube-heatmap-clipper](https://github.com/naufaljct48/youtube-heatmap-clipper), ffmpeg, yt-dlp, faster-whisper.
- **Your clips are not everyone's clips.** Claude reads the transcript and picks moments rivals have not clipped yet, so your clip is not a copy of theirs.

Works with FARMOS.ro, Content Rewards, Vyro, Clout Pact, and any site you list.

| Skill | What it does |
|---|---|
| `/clip-scout` | Scans the sites in `clipping.json` for active campaigns, reads their rules, creates `campaigns/<platform>-<name>/campaign.json` + `rules.md`, writes `campaigns/OVERVIEW.md`. |
| `/clip-rivals <folder>` | Collects competing clips (campaign hashtag on TikTok/Instagram, platform leaderboard), their views and post times, and writes what the clips over the pay threshold do differently from ours. |
| `/clip-make <folder>` | Makes clips from the campaign's allowed sources: checks the source list is current, picks moments (hook, story, numbers, not already clipped by rivals), cuts 9:16 with captions, puts the required image and text on the clip, leaves it in `to_post/`. One sample first. |
| `/post-clip <folder>` | Posts the next clip from `to_post/` to TikTok (TikTok Studio), sets caption, hashtags and the branded-content label, submits the link on the campaign page, logs it in `posted.csv`. |
| `/clip-status [folder]` | Reads views and platform status of our posted clips and estimates payout under the campaign's rules. |

**Tested end to end (Windows 11, December 2026), on real FARMOS, Clout Pact, Content Rewards, Vyro and TikTok pages:**
- `/clip-scout` found and read the active campaigns; `/clip-rivals` read 161 rival clips with views; `/clip-status` read our views and FARMOS status.
- `/clip-make` made clips from YouTube and Instagram sources, with the campaign's required image and text.
- `/post-clip` posted a clip to TikTok with caption, hashtags and the branded-content label, and submitted it to FARMOS ("Clip trimis"). Platforms accept clips only from a TikTok account you verified on them (FARMOS: "Conturi sociale", a code in your TikTok bio); the skill checks this before posting.

## Layout of a workspace

```
clipping.json                  # sites to scan, your accounts, ffmpeg path
campaigns/
  OVERVIEW.md                  # written by /clip-scout
  vyro-acme-podcast/
    campaign.json              # rules as data (template: campaign.example.json)
    rules.md                   # rules as read, with date
    to_post/3 title.mp4        # clips ready to post, numbered
    posted.csv                 # our clips (/post-clip, /clip-status)
    rivals.csv, rivals.md      # competition (/clip-rivals)
    src/                       # downloaded non-YouTube sources (/clip-make)
clips/                         # renders and candidate lists (/clip-make)
```

## Requirements

- A Claude plan that includes Claude Code and Claude in Chrome (Pro or higher), the Chrome extension installed, and you logged in to TikTok and the campaign sites yourself.
- Python 3.11+, Git, ffmpeg.
- For `/clip-make`: [youtube-heatmap-clipper](https://github.com/naufaljct48/youtube-heatmap-clipper) (MIT), which does the 9:16 cropping and captions. Optional: faster-whisper, for sources that are not on YouTube.

## Install

```bash
./install.sh        # copies skills/* into ~/.claude/skills/

# for /clip-make (Windows, PowerShell; see that repo's README for macOS/Linux)
git clone https://github.com/naufaljct48/youtube-heatmap-clipper
cd youtube-heatmap-clipper
.\update-ffmpeg.ps1                     # or use your own ffmpeg with libx264, AAC, libass
python -m venv venv
.\venv\Scripts\python.exe -m pip install -U -r requirements.txt
.\venv\Scripts\python.exe -m pip install whisper-ctranslate2   # optional: Instagram/TikTok/local sources
```

Then copy `clipping.example.json` to your workspace as `clipping.json` and edit it (accounts, `clipper_dir`, sites).

## Limits

- The skills only read pages, except `/post-clip`, which posts and submits. None of them signs up, logs in, joins a campaign, accepts terms, solves captchas, or likes/follows/comments.
- Automated posting from a browser may break TikTok's terms. The risk of reduced reach on a new account is not measured.
- Site layouts change. The skills find elements by their text, not by selectors.
- `/post-clip` posts to TikTok only.
- Built and run on Windows 11.
- Moment picking in `hd.py` has rules for Romanian (words a clip must not start with, promo lines). Other languages work, without those rules.
- `hd.py` needs YouTube captions; the heatmap exists only on videos with enough views.
- Whisper runs on the GPU only if CUDA libraries are installed; otherwise on the CPU (a 64 s reel took 45 s on one test machine).
- Downloading sources may be against a platform's terms; use only material the campaign gives you.

## License

Not affiliated with or endorsed by Anthropic. "Claude" and "Claude Code" are Anthropic's products; this is a community project that uses them.


MIT. `skills/clip-make/scripts/hd.py` adapts candidate and scoring code from
[lovish-gautam07/cliprank](https://github.com/lovish-gautam07/cliprank) (MIT, Copyright (c) 2026 Lovish Gautam).
`/clip-make` uses [youtube-heatmap-clipper](https://github.com/naufaljct48/youtube-heatmap-clipper) (MIT) as an installed dependency; none of its code is copied here.
