"""EDL (Edit Decision List) schema, validation, and helpers.

The LLM-doing-the-reasoning lives in the conversation, not in code. This module just
defines the schema and validates EDLs the agent (or any caller) produces.

Schema (canonical):

    {
      "format": "reel",                              # one of formats/<name>.md keys
      "play_res": [1080, 1920],
      "duration": 60.0,                              # required, total output duration
      "inputs": {                                    # named input map → file path
        "voice": "source.mov",                        # talking-head w/ voice (also primary audio)
        "screen_a": "explainer_internal_v1.mp4",
        "music":  "music.mp3"                         # optional
      },
      "video_tracks": [
        {
          "panel": "top",                            # for split-screen formats: top|bottom|main
          "segments": [
            { "in": 0.0, "out": 7.0, "input": "screen_a", "src_in": 0.0, "src_out": 7.0,
              "grade": "cool_clean", "zoom": 1.00, "scale_height": 960, "crop": [1080,960] }
            ...
          ]
        },
        {
          "panel": "bottom",
          "segments": [ ... ]
        }
      ],
      "audio": {
        "voice_input": "voice", "voice_loudnorm_I": -14,
        "music_input": "music", "music_start": 8.0, "music_loudnorm_I": -26,
        "sidechain": {"threshold": 0.04, "ratio": 10, "attack": 10, "release": 400},
        "fade_in": 0.3, "fade_out": 1.0, "cut_fade_ms": 30
      },
      "captions": {
        "from_srt": "work/source.refined.srt",
        "profile": "reel_pop_3word",
        "words_json": "work/source.words.json"        # optional, required for karaoke
      },
      "overlays": [],                                 # P5
      "video_fade": {"in": 0.3, "out": 1.0}
    }

Usage:
    uv run python helpers/edl_planner.py validate work/edl.json
    uv run python helpers/edl_planner.py example > work/edl.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


REQUIRED_TOP = {"format", "duration", "inputs", "video_tracks", "audio"}
REQUIRED_AUDIO = {"voice_input"}


def validate(edl: dict, cwd: Path = Path(".")) -> tuple[bool, list[str]]:
    issues: list[str] = []
    missing = REQUIRED_TOP - set(edl)
    if missing:
        issues.append(f"missing top-level keys: {sorted(missing)}")
    inputs = edl.get("inputs", {})
    for name, p in inputs.items():
        if not (cwd / p).exists():
            issues.append(f"input {name!r} → file not found: {p}")
    audio = edl.get("audio", {})
    if REQUIRED_AUDIO - set(audio):
        issues.append(f"audio missing keys: {sorted(REQUIRED_AUDIO - set(audio))}")
    if audio.get("voice_input") and audio["voice_input"] not in inputs:
        issues.append(f"audio.voice_input {audio['voice_input']!r} not in inputs")
    if audio.get("music_input") and audio["music_input"] not in inputs:
        issues.append(f"audio.music_input {audio['music_input']!r} not in inputs")
    duration = edl.get("duration", 0)
    for ti, track in enumerate(edl.get("video_tracks", [])):
        segs = track.get("segments", [])
        if not segs:
            issues.append(f"track {ti}: empty segments")
            continue
        # contiguous, ascending
        prev_out = 0.0
        for si, s in enumerate(segs):
            if abs(s["in"] - prev_out) > 0.01:
                issues.append(f"track {ti} seg {si}: gap/overlap at in={s['in']} (prev_out={prev_out})")
            if s["out"] <= s["in"]:
                issues.append(f"track {ti} seg {si}: out <= in")
            prev_out = s["out"]
        if abs(segs[-1]["out"] - duration) > 0.05:
            issues.append(f"track {ti}: final segment out={segs[-1]['out']} != duration={duration}")
    return len(issues) == 0, issues


def example_edl() -> dict:
    return {
        "format": "reel",
        "play_res": [1080, 1920],
        "duration": 30.0,
        "inputs": {"voice": "source.mov", "screen_a": "screen.mp4"},
        "video_tracks": [
            {
                "panel": "top",
                "segments": [
                    {"in": 0.0, "out": 15.0, "input": "screen_a", "src_in": 0.0, "src_out": 15.0,
                     "grade": "cool_clean", "zoom": 1.00, "scale_height": 960, "crop": [1080, 960]},
                    {"in": 15.0, "out": 30.0, "input": "screen_a", "src_in": 20.0, "src_out": 35.0,
                     "grade": "cool_clean", "zoom": 1.00, "scale_height": 960, "crop": [1080, 960]},
                ],
            },
            {
                "panel": "bottom",
                "segments": [
                    {"in": 0.0, "out": 5.0, "input": "voice", "src_in": 0.0, "src_out": 5.0,
                     "grade": "neutral_punch", "zoom": 1.00, "scale_height": 960, "crop": [1080, 960]},
                    {"in": 5.0, "out": 15.0, "input": "voice", "src_in": 5.0, "src_out": 15.0,
                     "grade": "neutral_punch", "zoom": 1.08, "scale_height": 1037, "crop": [1080, 960]},
                    {"in": 15.0, "out": 30.0, "input": "voice", "src_in": 15.0, "src_out": 30.0,
                     "grade": "neutral_punch", "zoom": 1.15, "scale_height": 1104, "crop": [1080, 960]},
                ],
            },
        ],
        "audio": {
            "voice_input": "voice",
            "voice_loudnorm_I": -14,
            "music_input": None,
            "fade_in": 0.3,
            "fade_out": 1.0,
            "cut_fade_ms": 30,
        },
        "captions": {
            "from_srt": "work/source.refined.srt",
            "profile": "reel_pop_3word",
            "words_json": "work/source.words.json",
        },
        "video_fade": {"in": 0.3, "out": 1.0},
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("edl", type=Path)
    sub.add_parser("example")
    args = ap.parse_args()

    if args.cmd == "validate":
        edl = json.loads(args.edl.read_text())
        ok, issues = validate(edl, cwd=args.edl.parent.parent.resolve())
        if ok:
            print("OK")
            return 0
        for i in issues:
            print(i)
        return 1
    if args.cmd == "example":
        print(json.dumps(example_edl(), indent=2))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
