"""Local music library — indexed by mood, BPM, and license at ~/.video-studio/music/.

Library layout (created on first use):

    ~/.video-studio/music/
    ├── index.yaml
    └── tracks/
        └── *.mp3 / *.wav / *.m4a

``index.yaml`` schema (a list):

    - file: voltaic-driving.mp3
      mood: [high-energy, electronic, tech-demo]
      bpm: 128
      key: A minor
      license: CC-BY-4.0
      attribution: "Voltaic Drive by ArtistX — CC BY 4.0 — https://..."
      duration: 184
      intro_silence_end: 8.0

Usage:
    uv run python helpers/music.py list [--mood <m>]
    uv run python helpers/music.py select --duration 60 [--mood electronic] [--bpm 120]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import yaml  # type: ignore
except Exception:
    yaml = None


LIB_DIR = Path.home() / ".video-studio" / "music"
INDEX = LIB_DIR / "index.yaml"


def _load_index() -> list[dict]:
    if not INDEX.exists():
        return []
    if yaml is None:
        raise RuntimeError("pyyaml not installed — `uv pip install pyyaml`")
    return yaml.safe_load(INDEX.read_text()) or []


def select(mood: str | None, duration: float, bpm: int | None = None) -> dict | None:
    tracks = _load_index()
    eligible = [
        t for t in tracks
        if (mood is None or any(mood.lower() in m.lower() for m in (t.get("mood") or [])))
        and float(t.get("duration", 0)) >= duration + (t.get("intro_silence_end", 0))
    ]
    if not eligible:
        return None
    if bpm is None:
        return eligible[0]
    return min(eligible, key=lambda t: abs(int(t.get("bpm", 0)) - bpm))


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
    if args.cmd == "list":
        tracks = _load_index()
        if args.mood:
            tracks = [t for t in tracks if any(args.mood.lower() in m.lower() for m in (t.get("mood") or []))]
        print(json.dumps(tracks, indent=2))
        return 0
    if args.cmd == "select":
        result = select(args.mood, args.duration, args.bpm)
        print(json.dumps(result, indent=2))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
