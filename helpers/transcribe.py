"""Transcribe audio/video to word-level SRT using faster-whisper (+ optional WhisperX diarization).

Free, local, no paid API. Outputs an SRT alongside the source, plus a `.words.json` with
per-word timestamps used downstream by `pack_takes.py` and the EDL planner.

Usage:
    uv run python helpers/transcribe.py <input> [--diarize] [--model large-v3] [--lang en]

Output files (in the same dir as the input, unless --out-dir is given):
    <stem>.srt              # word-level cues
    <stem>.words.json       # [{start, end, word, speaker?, prob}, ...]
    <stem>.transcript.txt   # plain-text transcript

PHASE: P1
"""
import argparse
import json
import sys
from pathlib import Path


def transcribe(
    src: Path,
    out_dir: Path,
    model: str = "large-v3",
    lang: str | None = None,
    diarize: bool = False,
) -> dict:
    """Run faster-whisper on ``src``, optionally diarize with WhisperX.

    Returns a dict with keys: srt_path, words_json_path, transcript_txt_path.

    TODO(P1): wire faster-whisper, write SRT, write words.json. If ``diarize`` is True,
    run WhisperX speaker diarization and attach speaker labels to each word.
    """
    raise NotImplementedError("P1 — implement faster-whisper transcription")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input", type=Path)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--lang", default=None)
    ap.add_argument("--diarize", action="store_true")
    args = ap.parse_args()

    out_dir = args.out_dir or args.input.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    result = transcribe(args.input, out_dir, args.model, args.lang, args.diarize)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
