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


def best_take(take_specs: list[dict], words_jsons: list[Path] | None = None) -> dict:
    """Pick the best take from N candidates.

    Each ``take_spec`` is a dict with keys:
        id (str), audio (Path-like), text (str), duration (float)

    Optional ``words_jsons`` (parallel to take_specs) gives word-prob arrays for confidence
    scoring. If omitted, picks by audio RMS energy alone.

    Scoring:
        score = 0.4 * rms_z + 0.4 * avg_conf_z + 0.2 * text_completeness

    Returns the winning take spec plus a ``score`` field.
    """
    import json
    import statistics
    import subprocess
    import shutil

    ffmpeg = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
    if not Path(ffmpeg).exists():
        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"

    rms_values: list[float] = []
    for spec in take_specs:
        res = subprocess.run(
            [ffmpeg, "-v", "info", "-i", str(spec["audio"]), "-af", "astats=metadata=1:reset=1",
             "-f", "null", "-"],
            capture_output=True, text=True,
        )
        # parse RMS_level overall from astats
        rms = -60.0
        for line in res.stderr.splitlines():
            if "RMS level dB:" in line:
                try:
                    rms = float(line.split(":")[-1].strip())
                except ValueError:
                    pass
        rms_values.append(rms)

    conf_values: list[float] = []
    if words_jsons:
        for wj in words_jsons:
            if wj and Path(wj).exists():
                try:
                    data = json.loads(Path(wj).read_text())
                    probs = [w.get("prob", 0.0) for w in data]
                    conf_values.append(sum(probs) / len(probs) if probs else 0.0)
                except Exception:
                    conf_values.append(0.0)
            else:
                conf_values.append(0.0)
    else:
        conf_values = [0.0] * len(take_specs)

    def _zscore(xs: list[float]) -> list[float]:
        if not xs or all(x == xs[0] for x in xs):
            return [0.0] * len(xs)
        m = sum(xs) / len(xs)
        sd = statistics.pstdev(xs) or 1.0
        return [(x - m) / sd for x in xs]

    rms_z = _zscore(rms_values)
    conf_z = _zscore(conf_values)
    text_completeness = [min(1.0, len((s.get("text") or "").split()) / 30) for s in take_specs]
    completeness_z = _zscore(text_completeness)

    scored: list[dict] = []
    for spec, rz, cz, tz in zip(take_specs, rms_z, conf_z, completeness_z):
        score = 0.4 * rz + 0.4 * cz + 0.2 * tz
        scored.append({**spec, "score": round(score, 3), "rms_db": round(rms_values[take_specs.index(spec)], 2)})
    scored.sort(key=lambda s: s["score"], reverse=True)
    return scored[0]


def snap_to_beats(cut_times: list[float], beats: list[float], tolerance: float = 0.15) -> list[float]:
    """Snap each cut time to the nearest beat within tolerance; otherwise keep original.

    VO sync wins over beat sync — caller decides which cuts to snap.
    """
    if not beats:
        return cut_times
    out: list[float] = []
    for t in cut_times:
        nearest = min(beats, key=lambda b: abs(b - t))
        out.append(nearest if abs(nearest - t) <= tolerance else t)
    return out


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

    bt = sub.add_parser("best-take")
    bt.add_argument("takes_json", type=Path, help="JSON list of {id, audio, text, duration, words_json?}")

    sb = sub.add_parser("snap-beats")
    sb.add_argument("cuts", help="comma-separated times in seconds")
    sb.add_argument("beats_file", type=Path, help="output of scripts/detect_bpm.py")
    sb.add_argument("--tolerance", type=float, default=0.15)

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
    if args.cmd == "best-take":
        specs = json.loads(args.takes_json.read_text())
        words = [Path(s["words_json"]) if s.get("words_json") else None for s in specs]
        result = best_take(specs, words)
        print(json.dumps(result, indent=2))
        return 0
    if args.cmd == "snap-beats":
        cuts = [float(x) for x in args.cuts.split(",")]
        beats: list[float] = []
        for line in args.beats_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("BPM"):
                continue
            try:
                beats.append(float(line))
            except ValueError:
                continue
        out = snap_to_beats(cuts, beats, args.tolerance)
        print(",".join(f"{x:.3f}" for x in out))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
