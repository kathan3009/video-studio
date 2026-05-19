"""Self-evaluate a rendered video before showing it to the user.

Runs three classes of checks against ``edit/final.mp4``:

    Frame-level (uses helpers/timeline_view.py on the rendered output)
        - No black bars at panel seams (for split-screen formats)
        - Caption text doesn't overflow horizontal margins
        - First frame matches intended opening composition
        - At every EDL cut boundary, expected content is visible
        - For explainer: highlight rectangles actually overlap their target rects
        - For explainer: cursor lands on the clicked element

    Audio-level (ffmpeg volumedetect + EBU R128)
        - Voice mean within target LUFS ± 4 dB
        - Voice peak ≤ -1 dB (no clipping)
        - No 0-amplitude segments > 100ms (audio dropouts)

    Structural (ffprobe)
        - Resolution and framerate match format spec
        - Duration matches EDL total ± 0.1s
        - h264 / aac codecs as expected

Returns a verdict + per-check issues. If issues found, the agent should:
    1. Read the issue list
    2. Adjust the EDL (timestamps, layout, captions, audio mix)
    3. Re-render
    4. Re-run self-eval

Max 3 fix loops. After that, report failures to user explicitly — don't claim success.

Usage:
    uv run python helpers/self_eval.py work/edl.json edit/final.mp4

PHASE: P2
"""
import argparse
import json
import sys
from pathlib import Path


def evaluate(edl_path: Path, rendered: Path) -> dict:
    """Run all checks. Returns {"ok": bool, "issues": [...], "checks_run": int}.

    TODO(P2):
    - Frame checks: extract frames at cut boundaries via ffmpeg, run timeline_view on rendered output
    - Audio checks: ffmpeg -af volumedetect, parse mean/max dB; ffmpeg -af ebur128 for LUFS
    - Structural: ffprobe, compare to EDL.format spec
    - Per-format extras: read formats/<name>.md verification checklist, apply
    """
    raise NotImplementedError("P2 — implement self-eval")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("edl", type=Path)
    ap.add_argument("rendered", type=Path)
    args = ap.parse_args()
    verdict = evaluate(args.edl, args.rendered)
    print(json.dumps(verdict, indent=2))
    return 0 if verdict.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
