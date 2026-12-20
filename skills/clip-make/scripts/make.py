"""Render the clips chosen from hd.py output with the youtube-heatmap-clipper engine.

Run from your workspace, with the clipper's venv (CLIPPER_DIR = where you cloned it, default ~/youtube-heatmap-clipper):
  PYTHONUTF8=1 $CLIPPER_DIR/venv/Scripts/python.exe <this folder>/make.py <ID> --sents 65-67 --viral \
      --brand-image img.png --brand-text "Required text" --brand-small --title "1=Title"

Reads clips/_candidates/<ID>.json (run hd.py first), downloads only the chosen sections,
cleans the YouTube captions (>>, [tags], repeated words) and writes 9:16 clips to clips/<ID>/.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path.cwd()  # the workspace (the folder with clipping.json)
TOOL = Path(os.environ.get("CLIPPER_DIR", Path.home() / "youtube-heatmap-clipper")).resolve()
sys.path.insert(0, str(TOOL))

import subtitles  # noqa: E402
from render import Settings, render  # noqa: E402
from sources import metadata, prepare  # noqa: E402
from transcript import Cue, Track, source_track, trim  # noqa: E402

TAG = re.compile(r"\[[^\]]*\]")
PAD_BEFORE = 0.15  # seconds before the first word
PAD_AFTER = 0.40  # after the last word, so the last syllable is not cut
MAX_REPEAT = 4  # longest repeated word group that gets removed


def norm(word: str) -> str:
    return re.sub(r"[^\w]", "", word.lower())


def clean_text(text: str) -> str:
    return " ".join(TAG.sub("", text.replace(">>", "")).split())


def dedupe(items: list, key) -> list:
    """Remove immediate repeats of 1..MAX_REPEAT words: 'so so so' -> 'so'."""
    out: list = []
    for item in items:
        out.append(item)
        for n in range(1, MAX_REPEAT + 1):
            if len(out) >= 2 * n and all(
                key(out[-n + i]) == key(out[-2 * n + i]) and key(out[-n + i])
                for i in range(n)
            ):
                del out[-n:]
                break
    return out


CLITIC = {"s", "n", "l", "m", "v", "i", "mi", "ți", "și", "să", "ne", "te", "le", "ce", "nu", "într", "dintr", "printr", "c"}
AFTER = {"a", "am", "ai", "au", "aș", "ar", "o", "e", "i", "un", "l", "mi", "și", "ți"}
SAFE = {("s", None), ("n", None), ("l", None), ("m", None), ("v", None), ("i", None), ("c", None),
        ("într", None), ("dintr", None), ("printr", None), ("să", "i"), ("să", "mi"), ("să", "și"), ("să", "l"),
        ("mi", "a"), ("ți", "a"), ("și", "a"), ("și", "au"), ("nu", "i"), ("ce", "i"), ("le", "a"), ("ne", "a")}


def hyphenate(words: list) -> list:
    """Romanian automatic captions write 's a', 'n am', 'intr un': join them with a hyphen."""
    out = []
    for w in words:
        if out:
            a, b = out[-1].word.lower(), w.word.lower().rstrip(".,?!")
            if a in CLITIC and b in AFTER and ((a, None) in SAFE or (a, b) in SAFE):
                out[-1] = replace(out[-1], word=out[-1].word + "-" + w.word, end=w.end)
                continue
        out.append(w)
    return out


def apply_fixes(words: list, fixes: list[str]) -> list:
    """--fix 'wrong words=>right words': replace a sequence; its time is split evenly."""
    for fx in fixes:
        old, new = (x.split() for x in fx.split("=>", 1))
        key = [norm(x) for x in old]
        i = 0
        while i + len(key) <= len(words):
            if [norm(w.word) for w in words[i:i + len(key)]] == key:
                a, b = words[i].start, words[i + len(key) - 1].end
                step = (b - a) / max(len(new), 1)
                repl = [replace(words[i], word=t, start=a + k * step, end=a + (k + 1) * step) for k, t in enumerate(new)]
                words[i:i + len(key)] = repl
                i += len(repl)
            else:
                i += 1
    return words


def clean_track(track: Track | None, fixes: list[str] = ()) -> Track | None:
    if not track:
        return track
    # All words in one list, so repeats across cue boundaries are caught.
    flat = []
    for ci, cue in enumerate(track.cues):
        if cue.words:
            for w in cue.words:
                txt = clean_text(w.word)
                if txt:
                    flat.append((ci, replace(w, word=txt)))
        else:
            txt = clean_text(cue.text)
            if txt:
                flat.append((ci, replace(cue, text=txt)))
    flat = dedupe(flat, lambda x: norm(getattr(x[1], "word", None) or x[1].text))
    cues = []
    for ci in sorted({ci for ci, _ in flat}):
        parts = [p for c, p in flat if c == ci]
        if hasattr(parts[0], "word"):
            words = tuple(parts)
            cues.append(Cue(words[0].start, words[-1].end, " ".join(w.word for w in words), words))
        else:
            cues.extend(parts)
    # hyphens + fixes over the whole list (across cues), then back into cues
    tagged = [(ci, w) for ci, cue in enumerate(cues) for w in cue.words]
    if tagged:
        owner = {id(w): ci for ci, w in tagged}
        ws = apply_fixes(hyphenate([w for _, w in tagged]), list(fixes))
        groups: dict[int, list] = {}
        last = 0
        for w in ws:
            last = owner.get(id(w), last)
            groups.setdefault(last, []).append(w)
        cues = [Cue(g[0].start, g[-1].end, " ".join(w.word for w in g), tuple(g)) for _, g in sorted(groups.items())]
    return Track(track.name + " · curatat", tuple(cues))


FFMPEG = next((p for p in (TOOL / ".cache" / "ffmpeg" / "ffmpeg.exe",) if p.is_file()), None) or shutil.which("ffmpeg") or "ffmpeg"
FONT = "fonts/Montserrat/static/Montserrat-ExtraBold.ttf"  # relative to TOOL


def add_title(path: Path, title: str, size: int = 62, top: int = 250, width: int = 24) -> None:
    """Black title on a white box, centered at the top (below TikTok's 250 px UI zone), for the whole clip."""
    lines = textwrap.wrap(title, width=width)
    step = int(size * 1.45)
    with tempfile.TemporaryDirectory(dir=TOOL) as tmp:
        rel = Path(tmp).name
        filters = []
        for i, line in enumerate(lines):
            (Path(tmp) / f"l{i}.txt").write_text(line, encoding="utf-8")
            filters.append(
                f"drawtext=fontfile={FONT}:textfile={rel}/l{i}.txt:fontsize={size}:fontcolor=black:"
                f"box=1:boxcolor=white:boxborderw=18:x=(w-text_w)/2:y={top + i * step}"
            )
        out = path.with_name(path.stem + "_t.mp4")
        subprocess.run([str(FFMPEG), "-v", "error", "-y", "-i", str(path), "-vf", ",".join(filters),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-c:a", "copy", "-movflags", "+faststart", str(out)], cwd=TOOL, check=True)
        out.replace(path)


def add_brand(path: Path, image: Path, text: str, top: int = 985, img_w: int = 420,
              size: int = 34, width: int = 34) -> None:
    """The campaign's required image + its text below, centered, above the captions (on the chest, not the face)."""
    lines = textwrap.wrap(text, width=width)
    img_h = round(img_w * 402 / 1206 / 2) * 2  # aspect of the FARMOS image (1206x402); approximate for others
    y0 = top + img_h + 30
    step = int(size * 1.4)
    with tempfile.TemporaryDirectory(dir=TOOL) as tmp:
        rel = Path(tmp).name
        draws = []
        for i, line in enumerate(lines):
            (Path(tmp) / f"l{i}.txt").write_text(line, encoding="utf-8")
            draws.append(
                f"drawtext=fontfile={FONT}:textfile={rel}/l{i}.txt:fontsize={size}:fontcolor=black:"
                f"box=1:boxcolor=white:boxborderw=14:x=(w-text_w)/2:y={y0 + i * step}"
            )
        graph = f"[1:v]scale={img_w}:-2[lg];[0:v][lg]overlay=(W-w)/2:{top}," + ",".join(draws) + "[v]"
        out = path.with_name(path.stem + "_b.mp4")
        subprocess.run([str(FFMPEG), "-v", "error", "-y", "-i", str(path), "-i", str(image),
                        "-filter_complex", graph, "-map", "[v]", "-map", "0:a?",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-c:a", "copy", "-movflags", "+faststart", str(out)], cwd=TOOL, check=True)
        out.replace(path)


_phrases = subtitles.phrases


def short_phrases(tokens, measure, width, most=3):
    """The style of the hits: at most 3 words on screen at a time."""
    for group in _phrases(tokens, measure, width):
        for i in range(0, len(group), most):
            yield group[i:i + most]


def upper_track(track: Track | None) -> Track | None:
    if not track:
        return track
    cues = []
    for c in track.cues:
        words = tuple(replace(w, word=w.word.upper()) for w in c.words)
        cues.append(replace(c, text=c.text.upper(), words=words))
    return Track(track.name, tuple(cues))


def find(track: Track, phrase: str) -> list[tuple[float, float]]:
    """Where a phrase appears in the captions (start of its first word, end of its last)."""
    flat = [w for c in track.cues for w in c.words]
    want = [norm(x) for x in phrase.split()]
    out = []
    for i in range(len(flat) - len(want) + 1):
        if all(norm(flat[i + k].word) == want[k] for k in range(len(want))):
            out.append((flat[i].start, flat[i + len(want) - 1].end))
    return out


FONTS = TOOL / "fonts" / "Montserrat" / "static"


def header_png(path: Path, title: str, image: Path | None, text: str, width: int = 1080, small: bool = False) -> int:
    """Header graphic: rounded white card with the title + dark banner with the campaign image and its text. Returns the height.
    small=True: compact banner (104 px image height), so it does not cover the head."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    W = width
    tf = ImageFont.truetype(str(FONTS / "Montserrat-ExtraBold.ttf"), 60)
    bf = ImageFont.truetype(str(FONTS / "Montserrat-SemiBold.ttf"), 28 if small else 31)
    step = 35 if small else 40
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))

    def wrap(t, font, maxw):
        lines, cur = [], ""
        for word in t.split():
            test = (cur + " " + word).strip()
            if probe.textlength(test, font=font) <= maxw or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        return lines + ([cur] if cur else [])

    layers = []  # (box, radius, fill, draw_fn)
    y = 20
    if title:
        tl = wrap(title, tf, 880)
        lh = 74
        tw = max(probe.textlength(l, font=tf) for l in tl)
        cw, ch = int(tw) + 76, lh * len(tl) + 44
        x0 = (W - cw) // 2
        layers.append(((x0, y, x0 + cw, y + ch), 30, (255, 255, 255, 255),
                       [(l, tf, (0, 0, 0, 255), (W - probe.textlength(l, font=tf)) / 2, y + 22 + k * lh) for k, l in enumerate(tl)]))
        y += ch + 18
    logo = None
    if image:
        logo = Image.open(image).convert("RGBA")
        ih = 104 if small else 118
        logo = logo.resize((round(logo.width * ih / logo.height), ih), Image.LANCZOS)
        bl = wrap(text, bf, 400 if small else 470)
        bw_text = max(probe.textlength(l, font=bf) for l in bl)
        bw = logo.width + int(bw_text) + 56
        bh = ih + 16
        x0 = (W - bw) // 2
        tx = x0 + 8 + logo.width + 26
        ty = y + (bh - step * len(bl)) / 2
        layers.append(((x0, y, x0 + bw, y + bh), 26, (10, 10, 10, 235),
                       [(l, bf, (255, 255, 255, 255), tx, ty + k * step) for k, l in enumerate(bl)]))
        logo_pos = (x0 + 8, y + 8)
        y += bh
    H = y + 30
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for box, r, _, _ in layers:
        sd.rounded_rectangle((box[0], box[1] + 6, box[2], box[3] + 6), r, fill=(0, 0, 0, 110))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(canvas)
    for box, r, fill, texts in layers:
        d.rounded_rectangle(box, r, fill=fill)
        for t, font, color, x, yy in texts:
            d.text((x, yy), t, font=font, fill=color)
    if logo is not None:
        mask = Image.new("L", logo.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, logo.width - 1, logo.height - 1), 20, fill=255)
        canvas.paste(logo, logo_pos, mask)
    canvas.save(path)
    return H


def compose(raw: Path, out: Path, title: str = "", image: Path | None = None, text: str = "", top: int = 140,
            small: bool = False) -> None:
    """Header graphic at the top, above the face. Always starts from the clip without text (.raw.mp4)."""
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "header.png"
        header_png(png, title, image, text, small=small)
        subprocess.run([str(FFMPEG), "-v", "error", "-y", "-i", str(raw), "-i", str(png), "-filter_complex",
                        f"[0:v][1:v]overlay=0:{top}[v]", "-map", "[v]", "-map", "0:a?", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "copy",
                        "-movflags", "+faststart", str(out)], check=True)


SMALL = False


def finish(path: Path, title: str, image: Path | None, text: str) -> None:
    raw = path.with_suffix(".raw.mp4")
    path.replace(raw)
    compose(raw, path, title, image, text, small=SMALL)


def mmss(t: float) -> str:
    return f"{int(t // 60):02d}{int(t % 60):02d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", help="YouTube ID (clips/_candidates/<ID>.json must exist)")
    ap.add_argument("--n", type=int, default=3, help="how many top candidates to render")
    ap.add_argument("--pick", default="", help="ranks to render, e.g. 1,4,9 (instead of --n)")
    ap.add_argument("--resolution", choices=["720", "1080"], default="1080")
    ap.add_argument("--title", action="append", default=[], metavar="RANK=TEXT",
                    help='title in the white box for one rank, e.g. --title "9=He asked for 1,500,000 €"')
    ap.add_argument("--sents", action="append", default=[], metavar="A-B",
                    help="sentences A..B from clips/_candidates/<ID>.json as one clip (instead of --pick), e.g. 318-321")
    ap.add_argument("--span", action="append", default=[], metavar="A-B",
                    help="clip between seconds A and B (cut at word boundaries), e.g. 305.2-327")
    ap.add_argument("--fix", action="append", default=[], metavar="WRONG=>RIGHT",
                    help="caption fix, e.g. --fix '300000 €6 370=>300.000 - 370.000 €'")
    ap.add_argument("--viral", action="store_true",
                    help="big UPPERCASE captions, at most 3 words (the style of the hits)")
    ap.add_argument("--brand-image", type=Path, help="the campaign's required image")
    ap.add_argument("--brand-text", default="", help="the required text shown next to the image")
    ap.add_argument("--brand-small", action="store_true",
                    help="compact banner with the campaign image, under the title (does not cover the head)")
    a = ap.parse_args()
    global SMALL
    SMALL = a.brand_small

    vid = a.video.split("v=")[-1].split("/")[-1].split("?")[0]
    data = json.loads((ROOT / "clips" / "_candidates" / f"{vid}.json").read_text(encoding="utf-8"))
    ranks = [int(x) for x in a.pick.split(",") if x.strip()] or list(range(1, a.n + 1))
    chosen = [(r, data["top"][r - 1]) for r in ranks] if not (a.sents or a.span) else []
    for k, span in enumerate(a.sents, 1):
        i, j = map(int, span.split("-"))
        ss = data["sentences"]
        chosen.append((k, {"start": ss[i]["start"], "end": ss[j]["end"], "first": i, "last": j,
                           "flags": f"sentences {i}-{j}"}))
    for k, span in enumerate(a.span, len(chosen) + 1):
        x, y = map(float, span.split("-"))
        chosen.append((k, {"start": x, "end": y, "first": None, "last": None, "flags": f"seconds {span}"}))
    brand = a.brand_image.resolve() if a.brand_image else None
    titles = {int(k): v for k, v in (t.split("=", 1) for t in a.title)}

    os.chdir(TOOL)  # the engine looks for fonts/ relative to its folder
    opts = Settings(
        ratio="9:16", crop="speaker", resolution=a.resolution, subtitle=True,
        subtitle_source="youtube", language="auto",
        subtitle_size="large" if a.viral else "medium",
    )
    if a.viral:
        subtitles.phrases = short_phrases
    info = metadata(f"https://www.youtube.com/watch?v={vid}")
    track = clean_track(source_track(info, opts, print), a.fix)
    if a.viral:
        track = upper_track(track)
    outdir = ROOT / "clips" / vid
    ok = 0
    with prepare(vid, info, "sections", print) as source:
        for rank, c in chosen:
            sents = data["sentences"]
            if c["first"] is None:  # --span: cut at the words inside the interval
                words = [w for cue in track.cues for w in cue.words if c["start"] - 0.2 <= w.start < c["end"]]
                c = dict(c, start=words[0].start, end=words[-1].end)
                start, end = max(0.0, c["start"] - 0.1), c["end"] + 0.25
                path = outdir / f"{rank:02d}_{mmss(c['start'])}.mp4"
                t0 = time.monotonic()
                try:
                    res = render(source, start, end, opts, path, lambda s: None, track=trim(track, start, end))
                except Exception as exc:  # noqa: BLE001
                    print(f"#{rank} ERROR: {exc}", file=sys.stderr)
                    continue
                finish(path, titles.get(rank, ""), brand, a.brand_text)
                print(f"#{rank} {path.name} {end - start:.1f}s, {time.monotonic() - t0:.0f}s")
                ok += 1
                continue
            prev_end = sents[c["first"] - 1]["end"] if c["first"] > 0 else 0.0
            next_start = sents[c["last"] + 1]["start"] if c["last"] + 1 < len(sents) else info["duration"]
            # Pad only up to the neighbouring sentence, so its first word does not leak in.
            start = max(0.0, prev_end + 0.05, c["start"] - PAD_BEFORE)
            start = min(start, c["start"])
            end = min(info["duration"], next_start - 0.05, c["end"] + PAD_AFTER)
            end = max(end, c["end"])
            path = outdir / f"{rank:02d}_{mmss(c['start'])}.mp4"
            t0 = time.monotonic()
            try:
                res = render(source, start, end, opts, path, lambda s: None,
                             track=trim(track, start, end))
            except Exception as exc:  # noqa: BLE001
                print(f"#{rank} ERROR: {exc}", file=sys.stderr)
                continue
            finish(path, titles.get(rank, ""), brand, a.brand_text)
            tr = res.get("tracking") or {}
            print(f"#{rank} {path.name} {end - start:.1f}s, {time.monotonic() - t0:.0f}s render, "
                  f"faces {tr.get('face_samples')}/{tr.get('samples')} | {c['flags']}")
            ok += 1
    print(f"{ok}/{len(chosen)} in {outdir}")
    return int(ok != len(chosen))


if __name__ == "__main__":
    sys.exit(main())
