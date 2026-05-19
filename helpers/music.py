"""Local music library — indexed by mood, BPM, and license.

Library lives at ``~/.video-studio/music/`` with this layout:

    ~/.video-studio/music/
    ├── index.yaml              # mood, bpm, license, attribution_string per track
    └── tracks/
        ├── voltaic-driving.mp3
        ├── lofi-warm.mp3
        └── ...

``index.yaml`` schema:

    - file: voltaic-driving.mp3
      mood: [high-energy, electronic, tech-demo]
      bpm: 128
      key: A minor
      license: CC-BY-4.0
      attribution: "Voltaic Drive by ArtistX — CC BY 4.0 — https://..."
      duration: 184
      intro_silence_end: 8.0      # earliest safe music_start offset

Pick logic:

    1. Format profile suggests mood ("electronic" for reel, "cinematic" for explainer)
    2. User can override in chat ("pick something lofi")
    3. ``select()`` filters by mood + duration ≥ target → returns best BPM match

Attribution surfacing:

    Always include the ``attribution`` string in:
    - The final reply to the user (so they can paste it into Instagram captions)
    - ``edit/attribution.txt`` in the publish bundle
    Never bury attribution. CC-BY requires credit.

Usage:
    uv run python helpers/music.py list --mood tech-demo
    uv run python helpers/music.py select --mood tech-demo --duration 60 --bpm 120

PHASE: P6
"""
import argparse
import sys
from pathlib import Path


def select(mood: str | None, duration: float, bpm: int | None = None) -> dict | None:
    """Pick a track from the library. Returns track dict or None.

    TODO(P6):
    - Load ~/.video-studio/music/index.yaml
    - Filter by mood overlap (any), duration ≥ target
    - Rank by BPM proximity, return top
    """
    raise NotImplementedError("P6 — implement music library lookup")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list")
    l.add_argument("--mood", default=None)
    s = sub.add_parser("select")
    s.add_argument("--mood", default=None)
    s.add_argument("--duration", type=float, required=True)
    s.add_argument("--bpm", type=int, default=None)
    args = ap.parse_args()
    if args.cmd == "select":
        result = select(args.mood, args.duration, args.bpm)
        print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
