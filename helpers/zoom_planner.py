"""Plan smart ken-burns zoom for screen recordings.

Two modes:

    element_aware  — Use bounding boxes from Playwright capture metadata. Zoom centered
                     on the target element, ramped over the VO span.
    saliency       — For desktop/terminal where we don't have DOM. Detect frame-to-frame
                     changes (where pixels are moving), zoom toward that region.

Output: per-shot zoompan ffmpeg snippets that the composer injects.

Usage:
    uv run python helpers/zoom_planner.py plan work/shotlist.json work/edl.json

PHASE: P2
"""
import argparse
import sys
from pathlib import Path


def plan(shotlist: Path, edl: Path) -> list[dict]:
    """Return per-shot zoom plans: [{shot_id, mode, target_rect, t_start, t_end,
    zoom_in, zoom_out, ease}].

    TODO(P2):
    - element_aware: read target rect from shotlist, build zoompan from rect
    - saliency: ffmpeg framediff between samples, find centroid of motion, zoom there
    - ease defaults to 'ease_in_out_cubic'
    """
    raise NotImplementedError("P2 — implement zoom planning")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan"])
    ap.add_argument("shotlist", type=Path)
    ap.add_argument("edl", type=Path)
    args = ap.parse_args()
    print(plan(args.shotlist, args.edl))
    return 0


if __name__ == "__main__":
    sys.exit(main())
