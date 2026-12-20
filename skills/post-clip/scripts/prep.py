"""Prepare a clip for upload: check duration and format, compress under the size limit, grab a frame.

Usage:
  python prep.py <clip.mp4> [--ffmpeg CALE] [--max-mb 9.5] [--min-s 7] [--max-s 60] [--frame-at 1.0]

Writes to <clip folder>/_upload/:
  <name>.mp4  (only if the original is over the limit; otherwise the original is used)
  <name>.jpg  (one frame, so the title burned into the clip can be read)
Prints JSON to stdout: path, size_mb, duration_s, width, height, frame, warnings, errors.
Exits with code 1 if the clip can't be used (duration out of range, can't get under the limit).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CRFS = (25, 28, 31)  # crf 25 got clips under 10 MB on 2026-12-19; higher values only if needed


def find_ffmpeg(given: str | None) -> Path:
    for cand in (given, os.environ.get("FFMPEG"), shutil.which("ffmpeg")):
        if cand and Path(cand).exists():
            return Path(cand)
    sys.exit("ffmpeg not found: pass --ffmpeg, set FFMPEG or add it to PATH")


def probe(ffprobe: Path, path: Path) -> dict:
    out = subprocess.run(
        [str(ffprobe), "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    data = json.loads(out)
    st = data["streams"][0]
    return {"width": st["width"], "height": st["height"], "duration_s": round(float(data["format"]["duration"]), 2)}


def mb(path: Path) -> float:
    return round(path.stat().st_size / 1024 / 1024, 2)


def compress(ffmpeg: Path, src: Path, dst: Path, crf: int) -> None:
    subprocess.run(
        [str(ffmpeg), "-v", "error", "-y", "-i", str(src),
         "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(dst)],
        check=True,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--ffmpeg")
    ap.add_argument("--max-mb", type=float, default=9.5)
    ap.add_argument("--min-s", type=float, default=7)
    ap.add_argument("--max-s", type=float, default=60)
    ap.add_argument("--frame-at", type=float, default=1.0)
    a = ap.parse_args()

    src = Path(a.clip).resolve()
    if not src.exists():
        sys.exit(f"not found: {src}")
    ffmpeg = find_ffmpeg(a.ffmpeg)
    ffprobe = ffmpeg.with_name("ffprobe" + ffmpeg.suffix)
    if not ffprobe.exists():
        ffprobe = Path(shutil.which("ffprobe") or ffprobe)

    info = probe(ffprobe, src)
    warnings, fatal = [], []
    if not a.min_s <= info["duration_s"] <= a.max_s:
        fatal.append(f"duration {info['duration_s']} s is outside {a.min_s}-{a.max_s} s")
    if abs(info["width"] / info["height"] - 9 / 16) > 0.01:
        warnings.append(f"not 9:16 ({info['width']}x{info['height']})")

    outdir = src.parent / "_upload"
    outdir.mkdir(exist_ok=True)
    final = src
    if mb(src) > a.max_mb:
        dst = outdir / src.name
        for crf in CRFS:
            compress(ffmpeg, src, dst, crf)
            if mb(dst) <= a.max_mb:
                warnings.append(f"compressed with crf {crf}: {mb(src)} MB -> {mb(dst)} MB")
                break
        else:
            fatal.append(f"still {mb(dst)} MB after crf {CRFS[-1]}")
        final = dst

    frame = outdir / (src.stem + ".jpg")
    subprocess.run([str(ffmpeg), "-v", "error", "-y", "-ss", str(a.frame_at), "-i", str(src),
                    "-frames:v", "1", "-vf", "scale=540:-2", str(frame)], check=True)

    print(json.dumps({"path": str(final), "size_mb": mb(final), **info, "frame": str(frame),
                      "warnings": warnings, "errors": fatal}, ensure_ascii=False, indent=1))
    sys.exit(1 if fatal else 0)


if __name__ == "__main__":
    main()
