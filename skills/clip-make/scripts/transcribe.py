"""Transcribe local videos with faster-whisper, per-word timing, for make_local.py.

  $CLIPPER_DIR/venv/Scripts/python.exe transcribe.py <video.mp4> [...] [--language ro] [--model large-v3-turbo]

Writes <video>.words.json next to each video: [{start, end, text, words: [[start, end, word], ...]}].
Uses the GPU if CUDA works, otherwise the CPU (slower).
"""

import argparse
import json
import time
from pathlib import Path

from faster_whisper import WhisperModel


def load(model: str) -> WhisperModel:
    try:
        m = WhisperModel(model, device="cuda", compute_type="int8_float16")
        return m
    except Exception as exc:  # noqa: BLE001
        print(f"CUDA not available ({str(exc)[:80]}), using CPU")
        return WhisperModel(model, device="cpu", compute_type="int8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--language", default="ro")
    ap.add_argument("--model", default="large-v3-turbo")
    a = ap.parse_args()
    m = load(a.model)
    for v in a.videos:
        t = time.monotonic()
        try:
            segs, _ = m.transcribe(str(v), language=a.language, word_timestamps=True, vad_filter=True)
            segs = list(segs)
        except RuntimeError as exc:  # CUDA loads but its libraries are missing
            print(f"GPU failed ({str(exc)[:80]}), retrying on CPU")
            m = WhisperModel(a.model, device="cpu", compute_type="int8")
            segs, _ = m.transcribe(str(v), language=a.language, word_timestamps=True, vad_filter=True)
            segs = list(segs)
        out = [{"start": s.start, "end": s.end, "text": s.text.strip(),
                "words": [[w.start, w.end, w.word] for w in s.words]} for s in segs]
        v.with_suffix(".words.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(f"{v.name}: {len(out)} segments, {time.monotonic() - t:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
