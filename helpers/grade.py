"""Color grade presets — applied per segment via ffmpeg filter chains.

Presets:

    neutral_punch     — slight contrast + saturation bump (default for talking heads)
                        eq=contrast=1.06:saturation=1.10
    warm_cinematic    — warm tint, lifted blacks, slight desaturation
                        curves=preset=warmer,eq=contrast=1.08:saturation=0.95
    cool_clean        — cool tint, crisp contrast (good for product UIs)
                        curves=preset=cooler,eq=contrast=1.10
    low_key           — deep shadows, faded highlights (moody)
                        curves=master='0/0 0.4/0.3 0.7/0.65 1/0.95',eq=saturation=0.85
    vibrant           — punchy saturation, no contrast change (lifestyle)
                        eq=saturation=1.25
    monochrome        — pure black-and-white
                        hue=s=0
    teal_orange       — Hollywood teal-and-orange
                        curves=preset=color_negative

The EDL planner picks a preset per segment; user can override per-segment in chat.

Usage:
    uv run python helpers/grade.py list                     # show all presets
    uv run python helpers/grade.py preview <preset> <clip>  # render a still preview

PHASE: P2
"""
import argparse
import sys
from pathlib import Path


PRESETS = {
    "neutral_punch": "eq=contrast=1.06:saturation=1.10",
    "warm_cinematic": "curves=preset=warmer,eq=contrast=1.08:saturation=0.95",
    "cool_clean": "curves=preset=cooler,eq=contrast=1.10",
    "low_key": "curves=master='0/0 0.4/0.3 0.7/0.65 1/0.95',eq=saturation=0.85",
    "vibrant": "eq=saturation=1.25",
    "monochrome": "hue=s=0",
    "teal_orange": "curves=preset=color_negative",
}


def filter_chain(preset: str) -> str:
    """Return the ffmpeg filter chain for ``preset``."""
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {list(PRESETS)}")
    return PRESETS[preset]


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("preview")
    p.add_argument("preset")
    p.add_argument("clip", type=Path)
    p.add_argument("--out", type=Path, default=Path("work/grade_preview.png"))
    args = ap.parse_args()
    if args.cmd == "list":
        for k, v in PRESETS.items():
            print(f"{k:20s} {v}")
        return 0
    if args.cmd == "preview":
        # TODO(P2): ffmpeg -i clip -vf preset -vframes 1 out
        raise NotImplementedError("P2 — implement grade preview")
    return 0


if __name__ == "__main__":
    sys.exit(main())
