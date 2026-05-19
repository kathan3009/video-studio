"""Color grade presets — applied per segment via ffmpeg filter chains.

Pick a preset per segment in the EDL; user can override per-segment in chat.

Usage:
    uv run python helpers/grade.py list
    uv run python helpers/grade.py preview <preset> <clip> [--out preview.png]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


PRESETS: dict[str, str] = {
    "neutral_punch":   "eq=contrast=1.06:saturation=1.10",
    "warm_cinematic":  "eq=contrast=1.08:saturation=0.95:gamma_r=1.05:gamma_b=0.95",
    "cool_clean":      "eq=contrast=1.10:saturation=1.00:gamma_r=0.97:gamma_b=1.05",
    "low_key":         "eq=contrast=1.15:saturation=0.85:gamma=0.92",
    "vibrant":         "eq=contrast=1.04:saturation=1.25",
    "monochrome":      "hue=s=0,eq=contrast=1.10",
    "teal_orange":     "eq=saturation=1.15:gamma_r=1.06:gamma_b=0.94:gamma_g=1.02",
    "bright_lifestyle":"eq=brightness=0.04:contrast=1.05:saturation=1.18",
    "punchy_tech":     "eq=contrast=1.10:saturation=1.15:gamma=1.02",
}


def filter_chain(preset: str) -> str:
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {list(PRESETS)}")
    return PRESETS[preset]


def preview(preset: str, clip: Path, out: Path, t: float = 1.0) -> Path:
    ffmpeg = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
    if not Path(ffmpeg).exists():
        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg, "-v", "error", "-y", "-ss", f"{t}", "-i", str(clip),
         "-vf", filter_chain(preset), "-frames:v", "1", str(out)],
        check=True,
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("preview")
    p.add_argument("preset", choices=list(PRESETS))
    p.add_argument("clip", type=Path)
    p.add_argument("--out", type=Path, default=Path("work/grade_preview.png"))
    p.add_argument("--t", type=float, default=1.0)
    args = ap.parse_args()
    if args.cmd == "list":
        for k, v in PRESETS.items():
            print(f"{k:20s} {v}")
        return 0
    if args.cmd == "preview":
        preview(args.preset, args.clip, args.out, args.t)
        print(f"wrote {args.out}")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
