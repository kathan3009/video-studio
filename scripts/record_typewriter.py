"""Render code-typing animation as a video — no live editor required.

For "look at this code" beats in explainer/tutorial videos. Renders a fake editor pane
(with syntax highlighting) typing the supplied code at a configurable rate.

Renders to a transparent .mov so it composites cleanly over any background.

Inputs:
    --code <path>      file to render
    --lang <name>      language hint for syntax highlighting (auto-detected from ext otherwise)
    --wpm <int>        typing rate (default: 240 — fast but readable)
    --theme <name>     'dark' (default) | 'light' | 'github-dark' | 'monokai'
    --width <int>      pane width in px (default: 1280)
    --height <int>     pane height in px (default: 720)
    --out <path>       output .mov

Usage:
    uv run python scripts/record_typewriter.py --code app.py --lang python --out work/code.mov

PHASE: P3
"""
import argparse
import sys
from pathlib import Path


def render(code: str, lang: str, wpm: int, theme: str, size: tuple, out: Path) -> Path:
    """Render typewriter animation. Returns ``out``.

    TODO(P3):
    - pygments for syntax highlighting (tokens + per-token color)
    - PIL renders per-frame: each frame, append next character(s) according to wpm
    - ffmpeg concat PNG sequence with -c:v prores_ks -pix_fmt yuva444p10le for alpha
    """
    raise NotImplementedError("P3 — implement typewriter renderer")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", type=Path, required=True)
    ap.add_argument("--lang", default=None)
    ap.add_argument("--wpm", type=int, default=240)
    ap.add_argument("--theme", default="dark")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    render(args.code.read_text(), args.lang or args.code.suffix.lstrip("."),
           args.wpm, args.theme, (args.width, args.height), args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
