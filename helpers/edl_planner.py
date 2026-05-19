"""The cut brain — turns ``takes_packed.md`` + shotlist into an EDL (Edit Decision List).

The LLM does the reasoning; this module wraps the I/O and gives the LLM the structured
output schema. When running inside Claude Code, the agent reads takes_packed.md and the
shotlist directly and writes the EDL itself — this module just validates and persists it.

EDL schema (canonical):

    {
      "format": "reel",
      "duration": 60.0,
      "tracks": {
        "video": [
          {
            "id": "v01",
            "in": 0.0, "out": 7.2,
            "source": "source.mov", "src_in": 2.5, "src_out": 9.7,
            "panel": "bottom",
            "zoom": 1.06,
            "grade": "neutral_punch",
            "annotations": []
          },
          ...
        ],
        "audio": [
          { "id": "a_voice", "source": "source.mov", "track": "voice", "loudnorm": -14 },
          { "id": "a_music", "source": "music.mp3", "start": 8.0, "duck": "sidechain", "loudnorm": -26 }
        ],
        "captions": {
          "from_srt": "work/source.refined.srt",
          "style": "reel_pop_3word",
          "speaker_colors": {}
        },
        "overlays": [
          { "id": "ov1", "in": 12.0, "out": 16.0, "type": "manim", "spec": "fancy-curve" }
        ]
      },
      "fades": { "video_in": 0.3, "video_out": 1.0, "audio_in": 0.3, "audio_out": 1.0,
                 "cut_fade_ms": 30 }
    }

Per-cut decisions the EDL captures:
    - filler word cuts: any take span containing only filler is excluded
    - silence trimming: gaps > 400ms collapsed
    - multi-take selection: best-of-N picked by waveform RMS + Whisper confidence + LLM judgement
    - b-roll matching: top-panel cuts aligned to VO content
    - zoom punches: per-segment zoom factor
    - color grade per segment: profile name from formats/grade-presets.yaml
    - 30ms fade placement: applied at every cut boundary
    - caption chunking: defaults from format profile
    - animation triggers: [overlay:concept] in script → spec in overlays[]

Usage:
    uv run python helpers/edl_planner.py validate work/edl.json

PHASE: P2 (planning logic + validation), P3 (multi-format profiles)
"""
import argparse
import json
import sys
from pathlib import Path


def validate(edl_path: Path) -> bool:
    """Validate an EDL JSON file. Returns True if valid, else prints errors.

    TODO(P2): JSON schema validation + cross-checks (durations sum to total, no overlap
    on same panel, source files exist, captions SRT exists, etc.)
    """
    raise NotImplementedError("P2 — implement EDL validation")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("edl", type=Path)
    args = ap.parse_args()
    if args.cmd == "validate":
        ok = validate(args.edl)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
