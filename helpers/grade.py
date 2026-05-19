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

    # ── Dramatic Instagram-photographer presets (heavier grade chains) ─────────
    # moody_outdoor: Alex Strohl / Chris Burkard PNW look — crushed blacks, teal shadows,
    # amber highlights, strong contrast, subtle clarity. Best for nature, hikes, forests.
    "moody_outdoor":
        "curves=master='0/0 0.10/0.04 0.45/0.42 0.78/0.88 1/0.97',"
        "eq=contrast=1.20:saturation=1.10:gamma=0.95,"
        "colorbalance=rs=-0.08:gs=-0.02:bs=0.10:rh=0.14:gh=0.04:bh=-0.10,"
        "unsharp=luma_msize_x=5:luma_msize_y=5:luma_amount=0.5",

    # lush_nature: vibrant greens, rich warm sun, deep saturated shadows. Best for jungles,
    # gardens, autumn foliage, golden-hour landscapes.
    "lush_nature":
        "eq=contrast=1.18:saturation=1.28:gamma=0.97:gamma_g=1.08,"
        "curves=master='0/0 0.12/0.06 0.5/0.52 0.85/0.92 1/1',"
        "colorbalance=rs=-0.04:gs=0.06:bs=0.02:rh=0.06:gh=0.04:bh=-0.06,"
        "unsharp=luma_msize_x=5:luma_msize_y=5:luma_amount=0.4",

    # faded_film: VSCO-style washed, slightly desaturated, lifted-blacks film look. Best
    # for street, portraits, lifestyle, anything that should feel "shot on film".
    "faded_film":
        "curves=master='0/0.08 0.2/0.20 0.5/0.50 0.85/0.85 1/0.95',"
        "eq=contrast=1.05:saturation=0.85:gamma_r=1.04:gamma_b=0.97,"
        "colorbalance=rs=0.04:bs=-0.04:rh=0.06:bh=-0.06",

    # cinematic_drama: anamorphic-feel high contrast, crushed blacks + clipped whites,
    # heavy teal/orange split. Strongest grade. Use when you want "movie poster" energy.
    "cinematic_drama":
        "curves=master='0/0 0.08/0 0.5/0.5 0.92/1 1/1',"
        "eq=contrast=1.30:saturation=1.05:gamma=0.93,"
        "colorbalance=rs=-0.12:bs=0.14:rh=0.18:bh=-0.14,"
        "unsharp=luma_msize_x=5:luma_msize_y=5:luma_amount=0.7",

    # natural_daylight: premium travel-reel look for peaceful nature footage. Deep muted
    # forest greens leaning olive, warm reddish-brown trunks, soft cool shadows, gentle
    # golden daylight highlights, controlled bright sky. Designed against an EXCLUDE list:
    # no orange-teal split-tone, no crushed blacks, no neon greens, no fake-HDR sharpening,
    # no vignette. Realistic + clean + subtly enhanced. Reference vibe: a premium travel
    # reel shot during soft daylight in a national park.
    #
    # Differs from golden_hour_adventure by: removing colorbalance entirely (no obvious
    # split-tone), removing unsharp (no HDR-ish edge enhancement), pulling green roll-off
    # harder + mixing some red into green via colorchannelmixer (= deep olive greens),
    # and rolling the blue curve in highlights so the sky reads "bright but controlled"
    # rather than clean white.
    "natural_daylight":
        # Luma: gentle S, lifted blacks (preserves shadow detail), soft highlight roll-off
        "curves=master='0/0.04 0.22/0.20 0.5/0.50 0.82/0.85 1/0.96'"
            ":red='0/0.02 0.5/0.51 1/0.99'"        # subtle warmth — enough for sun + bark, not so much neutrals turn pink
            ":green='0/0.02 0.5/0.50 1/0.94'"      # roll off mutes neon greens; slight shadow lift for detail
            ":blue='0/0.03 0.5/0.49 1/0.94',"      # subtle cool shadow lift; controlled sky highlight roll-off
        # Modest contrast + saturation; very gentle warm bias via gamma
        "eq=contrast=1.05:saturation=1.04:gamma_r=1.01:gamma_g=0.98:gamma_b=0.99,"
        # Push greens toward olive without dulling: 4% red into green, slight green pull-back
        "colorchannelmixer=gr=0.04:gg=0.95",

    # golden_hour_adventure: cinematic, earthy, fresh, slightly dreamy. For nature B-roll
    # where you want it to feel like majestic peaceful wilderness — NOT the moody/crushed
    # Hollywood look. The "film-like fade" comes from the lifted black point (0→0.05)
    # and the highlight roll-off (1→0.97) so sky doesn't blow out. Cool shadows + warm
    # midtones + warm-glow highlights. Saturation kept modest (1.10) per the brief.
    #
    # Reference vibe: golden-hour landscape shots from travel-photographer Instagrams,
    # National Parks coffee-table books, REI commercial color.
    "golden_hour_adventure":
        # Luma S-curve: lift blacks (0→0.05), soft mids, roll off highlights (1→0.97)
        "curves=master='0/0.05 0.18/0.16 0.5/0.50 0.82/0.86 1/0.97'"
            ":red='0/0.04 0.5/0.54 1/1.00'"
            ":green='0/0.02 0.5/0.53 1/0.99'"
            ":blue='0/0.10 0.3/0.30 1/0.96',"
        # Modest contrast + saturation + slight warm/cool channel gammas
        "eq=contrast=1.10:saturation=1.10:gamma_r=1.03:gamma_g=1.02:gamma_b=0.98,"
        # Reinforce split: cool shadows (-rs, +bs), warm highlights (+rh, -bh).
        # gentle amounts — the brief said avoid over-saturation, but the SPLIT we still want.
        "colorbalance=rs=-0.04:gs=-0.02:bs=0.08:rh=0.08:gh=0.04:bh=-0.06,"
        # Subtle texture without going harsh — small amount for "fresh" feel
        "unsharp=luma_msize_x=5:luma_msize_y=5:luma_amount=0.3",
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
