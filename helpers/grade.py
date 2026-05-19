"""Color grade presets — applied per segment via ffmpeg filter chains.

Pick a preset per segment in the EDL; user can override per-segment in chat.

Usage:
    uv run python helpers/grade.py list
    uv run python helpers/grade.py preview <preset> <clip> [--out preview.png] [--t 1.0]
    uv run python helpers/grade.py grid <clip> [--presets a,b,c] [--out work/grades.png] [--t 1.0]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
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


def _ffmpeg() -> str:
    p = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
    if not Path(p).exists():
        p = shutil.which("ffmpeg") or "ffmpeg"
    return p


def filter_chain(preset: str) -> str:
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose from {list(PRESETS)}")
    return PRESETS[preset]


def preview(preset: str, clip: Path, out: Path, t: float = 1.0) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [_ffmpeg(), "-v", "error", "-y", "-ss", f"{t}", "-i", str(clip),
         "-vf", filter_chain(preset), "-frames:v", "1", str(out)],
        check=True,
    )
    return out


def grid(clip: Path, out: Path, presets: list[str] | None = None,
         t: float = 1.0, cell_w: int = 640, cell_h: int = 360) -> Path:
    """Render a labeled comparison grid of grade previews at time ``t``.

    Lays out previews in a near-square grid (cols = ceil(sqrt(N))). Each cell has a
    label bar across the top with the preset name. Useful for "which look do I want?"
    decisions — no LUT shopping required, just pick the one you like.
    """
    from PIL import Image, ImageDraw, ImageFont
    import math

    presets = presets or list(PRESETS)
    for p in presets:
        if p not in PRESETS:
            raise ValueError(f"unknown preset {p!r}")

    cols = math.ceil(math.sqrt(len(presets)))
    rows = math.ceil(len(presets) / cols)
    label_h = 40
    grid_im = Image.new("RGB", (cell_w * cols, (cell_h + label_h) * rows), (14, 16, 20))
    draw = ImageDraw.Draw(grid_im)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 22)
    except Exception:
        font = ImageFont.load_default()

    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for i, p in enumerate(presets):
            r, c = i // cols, i % cols
            x, y = c * cell_w, r * (cell_h + label_h)
            preview_path = preview(p, clip, tmp / f"{p}.png", t)
            with Image.open(preview_path) as im:
                im = im.resize((cell_w, cell_h), Image.LANCZOS)
                grid_im.paste(im, (x, y + label_h))
            draw.rectangle([(x, y), (x + cell_w, y + label_h)], fill=(20, 24, 30))
            draw.text((x + 12, y + 8), p, font=font, fill=(255, 220, 100))

    grid_im.save(out, optimize=True)
    print(f"[grade] wrote {out} ({grid_im.size[0]}x{grid_im.size[1]}, {len(presets)} presets @ t={t}s)",
          file=sys.stderr)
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
    g = sub.add_parser("grid")
    g.add_argument("clip", type=Path)
    g.add_argument("--presets", default=None, help="comma-separated subset (default: all)")
    g.add_argument("--out", type=Path, default=Path("work/grade_grid.png"))
    g.add_argument("--t", type=float, default=1.0)
    g.add_argument("--cell-width", type=int, default=640)
    g.add_argument("--cell-height", type=int, default=360)
    args = ap.parse_args()
    if args.cmd == "list":
        for k, v in PRESETS.items():
            print(f"{k:20s} {v}")
        return 0
    if args.cmd == "preview":
        preview(args.preset, args.clip, args.out, args.t)
        print(f"wrote {args.out}")
        return 0
    if args.cmd == "grid":
        presets = [p.strip() for p in args.presets.split(",")] if args.presets else None
        grid(args.clip, args.out, presets, args.t, args.cell_width, args.cell_height)
        print(f"wrote {args.out}")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
