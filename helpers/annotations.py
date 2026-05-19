"""Annotation overlays for screen recordings — applied in post, not baked into capture.

The architectural rule: capture clean (Playwright/desktop/terminal records with no
annotations). All annotations are ffmpeg overlay tracks layered on top during compose.
Means we can iterate annotation style without re-recording.

Supported annotations:

    highlight      — spotlight mask (50% dim outside target rect, full bright inside)
    arrow          — PIL-rendered arrow PNG pointing to a target rect, with optional label
    badge          — numbered step indicator (1, 2, 3, …) for tutorials
    click_ripple   — animated overlay at click coordinates (free ripple.mov matte)
    cursor_smooth  — replace real cursor with bezier-path simulated cursor
    cursor_trail   — fading trail behind simulated cursor (optional)
    diff_highlight — frame-diff between two states, color-mask changed regions

Each annotation knows its time range (in/out), target rect (px), and style. Compose stage
generates the ffmpeg filter snippets.

Input: ``shotlist.json`` (with target bounding boxes) + EDL annotation entries.
Output: ffmpeg filter_complex snippets injected into the render.

Usage:
    uv run python helpers/annotations.py render-overlays work/shotlist.json work/edl.json

PHASE: P2
"""
import argparse
import sys
from pathlib import Path


def render_overlays(shotlist: Path, edl: Path, out_dir: Path) -> dict:
    """Generate annotation overlay assets + ffmpeg filter snippets.

    TODO(P2):
    - For each annotation in EDL: render PNG asset (PIL), emit ffmpeg overlay snippet
    - Bezier-path cursor: precompute (t, x, y) points, render to per-frame overlay or
      use ffmpeg sendcmd with overlay coords
    - Return {"snippets": [...], "assets": [...]}
    """
    raise NotImplementedError("P2 — implement annotation rendering")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render-overlays")
    r.add_argument("shotlist", type=Path)
    r.add_argument("edl", type=Path)
    r.add_argument("--out-dir", type=Path, default=Path("work/overlays"))
    args = ap.parse_args()
    if args.cmd == "render-overlays":
        result = render_overlays(args.shotlist, args.edl, args.out_dir)
        print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
