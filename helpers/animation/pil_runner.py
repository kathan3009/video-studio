"""Render simple PIL-based animation overlays — no sub-agent overhead.

Use when:
    - Static graphic with fade-in / slide / scale
    - Simple text card
    - Logo bug
    - Watermark

For anything more complex, use manim_runner or remotion_runner.

Output: PNG sequence (frame-by-frame) → ffmpeg concat → transparent .mov.

PHASE: P5
"""
import argparse
import json
import sys
from pathlib import Path


def render(spec: dict, out_dir: Path) -> Path:
    raise NotImplementedError("P5 — implement PIL runner")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("work/overlays"))
    args = ap.parse_args()
    print(render(json.loads(args.spec.read_text()), args.out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
