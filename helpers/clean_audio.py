"""Clean audio before transcription / mixing — noise reduction + optional vocal isolation.

Pipeline:
    1. demucs vocal isolation (separates voice from background noise/music)
    2. rnnoise high-pass + denoise on the isolated voice stem
    3. (optional) re-mix with the non-vocal stems at attenuated level

Use when:
    - Footage has HVAC hum, keyboard clack, room echo
    - Recording has background music we want to remove before transcription
    - Voice is buried in ambient sound

Don't use when:
    - Audio is already clean studio quality (skip and save processing time)
    - The "noise" is actually wanted (laughter, reactions in a podcast)

Usage:
    uv run python helpers/clean_audio.py <input> [--isolate-vocals] [--out <path>]

PHASE: P1
"""
import argparse
import sys
from pathlib import Path


def clean(src: Path, dst: Path, isolate_vocals: bool = False) -> Path:
    """Clean audio. Returns path to cleaned output.

    TODO(P1):
    - If isolate_vocals: run demucs htdemucs_ft model, take vocals stem
    - Apply rnnoise-style denoise (use ffmpeg arnndn or pyrnnoise)
    - Apply highpass=80 + softer compression
    - Write to dst
    """
    raise NotImplementedError("P1 — implement demucs + rnnoise pipeline")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--isolate-vocals", action="store_true")
    args = ap.parse_args()
    out = args.out or args.input.with_stem(args.input.stem + ".cleaned")
    clean(args.input, out, args.isolate_vocals)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
