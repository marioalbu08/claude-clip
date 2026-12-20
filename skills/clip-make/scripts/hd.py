"""Find clip candidates in a YouTube video: its captions + "Most replayed" heatmap -> candidates.

Run from your workspace, with the youtube-heatmap-clipper venv:
    $CLIPPER_DIR/venv/Scripts/python.exe <this folder>/hd.py <URL or ID> [--top 15]

Writes the list to the console and clips/_candidates/<id>.json (candidates + sentences, for Claude to pick from).
Downloads no video: only captions and metadata.

Candidates, heatmap score and non-overlapping choice are adapted from
lovish-gautam07/cliprank (MIT, Copyright (c) 2026 Lovish Gautam): candidates.py, score.py.
Added here: YouTube json3 captions with per-word timing, cleanup of '>>' and [tags],
rules for Romanian (no clip starts on a dependent word, promo lines skipped), 13-35 s length.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from dataclasses import dataclass, asdict
from pathlib import Path

import yt_dlp

MIN_CLIP_S = 13.0
MAX_CLIP_S = 35.0
MAX_GAP_S = 1.5  # a pause longer than this always ends a sentence

# Romanian words a clip must not start with: they continue something said before.
DANGLING = {
    "și", "si", "dar", "deci", "că", "ca", "iar", "păi", "pai", "adică", "adica", "însă", "insa",
    "apoi", "atunci", "asta", "aia", "ăsta", "ăla", "aceasta", "acesta", "el", "ea", "ei", "ele",
    "da", "ok", "bine", "exact", "mhm", "deși", "sau", "ci", "pentru", "fiindcă", "deoarece",
}
PROMO = re.compile(
    r"abona|like|comentari|sponsor|partener|link(ul)? (din|în) descriere|cod(ul)? de reducere|"
    r"mulțumim că|vă mulțumesc că|ne vedem (data viitoare|săptămâna)|clopoțel", re.I)
TAG = re.compile(r"\[[^\]]*\]")


@dataclass
class Word:
    text: str
    start: float
    end: float
    new_speaker: bool


@dataclass
class Sentence:
    text: str
    start: float
    end: float
    new_speaker: bool


@dataclass
class Candidate:
    start: float
    end: float
    first: int
    last: int
    heat: float = 0.0
    score: float = 0.0
    flags: str = ""

    @property
    def duration(self) -> float:
        return self.end - self.start


def fetch(video: str, workdir: Path) -> tuple[dict, Path | None]:
    """Metadata (heatmap, duration) + Romanian captions as json3. Manual captions if they exist, else automatic."""
    opts = {
        "quiet": True, "no_warnings": True, "noprogress": True, "skip_download": True,
        "writesubtitles": True, "writeautomaticsub": True,
        "subtitleslangs": ["ro", "ro-orig"], "subtitlesformat": "json3",
        "outtmpl": str(workdir / "cap"),
    }
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(video, download=True)
    files = {p.name.split(".")[1]: p for p in workdir.glob("cap.*.json3")}
    manual = "ro" in (info.get("subtitles") or {})
    path = files.get("ro") if manual else (files.get("ro-orig") or files.get("ro"))
    info["_caption_kind"] = "manual" if manual else "automatic"
    return info, path


def parse_json3(path: Path) -> list[Word]:
    data = json.loads(path.read_text(encoding="utf-8"))
    events = [e for e in data.get("events", []) if e.get("segs")]
    raw: list[tuple[str, float]] = []
    ends: list[float] = []
    for e in events:
        t0 = e["tStartMs"] / 1000
        for s in e["segs"]:
            txt = s.get("utf8", "")
            if not txt.strip():
                continue
            raw.append((txt, t0 + s.get("tOffsetMs", 0) / 1000))
            ends.append((e["tStartMs"] + e.get("dDurationMs", 0)) / 1000)
    words: list[Word] = []
    pending_speaker = False
    for k, (txt, start) in enumerate(raw):
        if ">>" in txt:
            pending_speaker = True
            txt = txt.replace(">>", "")
        txt = TAG.sub("", txt).strip()
        if not txt:
            continue
        nxt = raw[k + 1][1] if k + 1 < len(raw) else ends[k]
        end = min(nxt, ends[k]) if ends[k] > start else nxt
        words.append(Word(txt, start, max(end, start + 0.05), pending_speaker))
        pending_speaker = False
    return words


def sentences_from(words: list[Word]) -> list[Sentence]:
    out: list[Sentence] = []
    cur: list[Word] = []

    def close():
        if cur:
            out.append(Sentence(" ".join(w.text for w in cur), cur[0].start, cur[-1].end, cur[0].new_speaker))
            cur.clear()

    for i, w in enumerate(words):
        gap = w.start - cur[-1].end if cur else 0.0
        span = cur[-1].end - cur[0].start if cur else 0.0
        # Automatic captions have no punctuation: also break on short pauses once a sentence gets long.
        if cur and (w.new_speaker or gap > MAX_GAP_S or (span > 8 and gap > 0.35) or span > 15):
            close()
        cur.append(w)
        if w.text.endswith((".", "?", "!")):
            close()
    close()
    return out


def heat_of(start: float, end: float, heatmap: list[dict]) -> float:
    """Time-weighted mean of the 'most replayed' value over the interval (cliprank, score.py)."""
    num = den = 0.0
    for b in heatmap:
        ov = min(b["end_time"], end) - max(b["start_time"], start)
        if ov > 0:
            num += ov * b["value"]
            den += ov
    return num / den if den else 0.0


def make_candidates(sents: list[Sentence], skip_before: float) -> list[Candidate]:
    out = []
    for i, first in enumerate(sents):
        if first.start < skip_before:
            continue
        for j in range(i, len(sents)):
            d = sents[j].end - first.start
            if d > MAX_CLIP_S:
                break
            if d >= MIN_CLIP_S:
                out.append(Candidate(first.start, sents[j].end, i, j))
    return out


def first_word(s: Sentence) -> str:
    return re.sub(r"[^\wăâîșțşţ]", "", s.text.split()[0].lower()) if s.text.split() else ""


# Content comes first. Topics of rival clips that passed 100K views (our analysis, 2026-12-19):
# an exact sum of money, status (apartments, brands, watches), family. The heatmap did not predict the hits.
CONTENT = [
    ("suma", 0.35, r"\d[\d.,]*\s*(€|euro|eur\b|lei|dolari|\$|mii|milioan|milion|miliard|apartament)|"
                   r"\b(milion|milioane|miliard|mii de|sute de)\b"),
    ("bani", 0.20, r"\bban[iu]|plăt|\bcost|scump|ieftin|salari|profit|datori|avere|bogat|sărac|apartament|"
                   r"chiri|brand|ceas|mașin|vil[ăe]\b"),
    ("familie", 0.15, r"\bcopi|\bfiul|\bfiica|\btat[ăa]|\bmam[ăa]|părinț|famili|nepo"),
    ("relatii", 0.15, r"\bsoți|nevast|iubit|femei|bărbat|divorț|căsători|aman[tț]"),
    ("conflict", 0.15, r"închisoare|pușcări|penitenciar|deținut|polițist|bătaie|\bmort|moarte|accident|"
                       r"droguri|frică|scandal|înșel"),
    ("romania", 0.10, r"românia|români\b|\bplec|străinătate"),
    ("numar", 0.10, r"\d"),
]
HEAT_WEIGHT = 0.15


def score(c: Candidate, sents: list[Sentence], heatmap: list[dict]) -> None:
    c.heat = heat_of(c.start, c.end, heatmap) if heatmap else 0.0
    text = " ".join(sents[i].text for i in range(c.first, c.last + 1)).lower()
    total, flags = HEAT_WEIGHT * c.heat, []
    for name, w, rx in CONTENT:
        if re.search(rx, text):
            total += w
            flags.append(name)
    if "?" in text:
        total += 0.10
        flags.append("intrebare")
    if first_word(sents[c.first]) in DANGLING:
        total -= 0.30
        flags.append("incepe-dependent")
    if sents[c.first].new_speaker:
        total += 0.05
        flags.append("vorbitor-nou")
    if not sents[c.last].text.endswith((".", "?", "!")):
        total -= 0.10
        flags.append("final-taiat")
    if c.duration <= 25:
        total += 0.05
    c.score = total
    c.flags = ",".join(flags)


def pick_top(cands: list[Candidate], k: int) -> list[Candidate]:
    """Greedy: best score first, skip anything that overlaps (cliprank, candidates.py)."""
    chosen: list[Candidate] = []
    for c in sorted(cands, key=lambda c: -c.score):
        if len(chosen) == k:
            break
        if not any(c.start < o.end and o.start < c.end for o in chosen):
            chosen.append(c)
    return chosen


def mmss(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--skip-intro", type=float, default=60.0, help="seconds skipped at the start")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        info, cap = fetch(a.video, Path(tmp))
        if not cap:
            print("This video has no Romanian captions on YouTube.")
            return 2
        words = parse_json3(cap)
    vid, heatmap = info["id"], info.get("heatmap") or []
    sents = sentences_from(words)
    sents = [s for s in sents if s.text]
    promo = {i for i, s in enumerate(sents) if PROMO.search(s.text)}
    cands = [c for c in make_candidates(sents, a.skip_intro)
             if not any(i in promo for i in range(c.first, c.last + 1))]
    for c in cands:
        score(c, sents, heatmap)
    top = pick_top(cands, a.top)

    print(f"{info.get('title')}\n{mmss(info['duration'])} | captions {info['_caption_kind']} | "
          f"{len(words)} words, {len(sents)} sentences, {len(cands)} candidates {MIN_CLIP_S:.0f}-{MAX_CLIP_S:.0f}s | "
          f"heatmap: {'yes' if heatmap else 'NO (Claude picks from the text)'}\n")
    for n, c in enumerate(top, 1):
        text = " ".join(sents[i].text for i in range(c.first, c.last + 1))
        print(f"{n:2}. {mmss(c.start)}-{mmss(c.end)} ({c.duration:.0f}s) heat {c.heat:.2f}"
              f"{' [' + c.flags + ']' if c.flags else ''}\n    https://youtu.be/{vid}?t={int(c.start)}\n    {text[:220]}\n")

    out = Path.cwd() / "clips" / "_candidates"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{vid}.json").write_text(json.dumps({
        "id": vid, "title": info.get("title"), "duration": info["duration"],
        "caption_kind": info["_caption_kind"], "heatmap": heatmap,
        "sentences": [asdict(s) for s in sents],
        "top": [asdict(c) | {"text": " ".join(sents[i].text for i in range(c.first, c.last + 1))} for c in top],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved: {out / (vid + '.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
