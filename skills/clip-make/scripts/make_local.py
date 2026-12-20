"""Clip from a local video (e.g. a downloaded Instagram reel) with a Whisper per-word transcript.

Run from your workspace, with the clipper's venv:
  PYTHONUTF8=1 $CLIPPER_DIR/venv/Scripts/python.exe <this folder>/make_local.py <video.mp4> \
      --span 12.3-45.0 --title "Title" --brand-image img.png --brand-text "Text" [--brand-small] [--fix "wrong=>right"]

Needs <video>.words.json next to the video (transcribe.py writes it).
The clip goes to clips/local/<name>_<start>.mp4. Cutting, captions and header are the ones in make.py.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make  # noqa: E402  (also puts the engine on sys.path)
from render import Settings, render  # noqa: E402
from transcript import Cue, Token, Track, trim  # noqa: E402
import subtitles  # noqa: E402


def load_track(path: Path) -> Track:
    segs = json.loads(path.read_text(encoding="utf-8"))
    cues = []
    for s in segs:
        words = tuple(Token(w[0], w[1], w[2].strip()) for w in s["words"] if w[2].strip())
        if words:
            cues.append(Cue(s["start"], s["end"], " ".join(w.word for w in words), words))
    return Track("whisper", tuple(cues))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--span", required=True, metavar="A-B", help="seconds A-B, cut at word boundaries")
    ap.add_argument("--title", default="")
    ap.add_argument("--fix", action="append", default=[], metavar="WRONG=>RIGHT")
    ap.add_argument("--brand-image", type=Path)
    ap.add_argument("--brand-text", default="")
    ap.add_argument("--brand-small", action="store_true")
    ap.add_argument("--no-subs", action="store_true", help="the source already has burned-in captions")
    a = ap.parse_args()

    video = a.video.resolve()
    track = make.upper_track(make.clean_track(load_track(video.with_suffix(".words.json")), a.fix))
    x, y = map(float, a.span.split("-"))
    words = [w for c in track.cues for w in c.words if x - 0.2 <= w.start < y]
    start, end = max(0.0, words[0].start - 0.1), words[-1].end + 0.25
    out = (make.ROOT / "clips" / "local" / f"{video.stem}_{make.mmss(start)}.mp4").resolve()
    brand = a.brand_image.resolve() if a.brand_image else None

    os.chdir(make.TOOL)  # the engine looks for fonts/ relative to its folder
    subtitles.phrases = make.short_phrases
    opts = Settings(ratio="9:16", crop="speaker", resolution="1080", subtitle=not a.no_subs,
                    subtitle_source="youtube", language="auto", subtitle_size="large")
    render(video, start, end, opts, out, lambda s: None, track=None if a.no_subs else trim(track, start, end))
    make.SMALL = a.brand_small
    make.finish(out, a.title, brand, a.brand_text)
    print(f"{out} {end - start:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
