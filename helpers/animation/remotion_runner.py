"""Render a Remotion component for kinetic typography / UI animation overlays.

Sub-agent should:

    1. Write a Remotion .tsx component implementing the spec
    2. Run ``npx remotion render <entry> <CompositionId> --output ...``
    3. Output WebM with alpha (VP9 + alpha) to work/overlays/<id>.webm
    4. Return path

Common specs handled here:
    - kinetic typography ("KEY METRIC: 99.9%" with motion)
    - animated lower-thirds (name + title cards)
    - logo reveals
    - progress bars / counters / pie charts

PHASE: P5
"""
import argparse
import json
import sys
from pathlib import Path


def render(spec: dict, out_dir: Path) -> Path:
    raise NotImplementedError("P5 — implement Remotion runner")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("work/overlays"))
    args = ap.parse_args()
    print(render(json.loads(args.spec.read_text()), args.out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
