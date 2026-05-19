"""Render a Manim scene from a high-level animation spec.

Sub-agent receives an overlay spec like:

    {
      "id": "ov1",
      "type": "manim",
      "spec": "plot of latency vs request count, two lines (before/after), labels",
      "duration": 4.0,
      "size": [1080, 720]
    }

Sub-agent should:

    1. Write a Manim scene .py that implements the spec
    2. Run ``manim render <scene>.py <SceneName> -r <w>,<h> -t``
    3. Output a transparent .mov to work/overlays/<id>.mov
    4. Return path to the rendered overlay

Usage:
    uv run python helpers/animation/manim_runner.py <spec.json>

PHASE: P5
"""
import argparse
import json
import sys
from pathlib import Path


def render(spec: dict, out_dir: Path) -> Path:
    """Render a Manim overlay from spec. Returns the .mov path.

    TODO(P5): generate Manim scene, run CLI, return path.
    """
    raise NotImplementedError("P5 — implement Manim runner")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("work/overlays"))
    args = ap.parse_args()
    spec = json.loads(args.spec.read_text())
    print(render(spec, args.out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
