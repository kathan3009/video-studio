"""Generate a teleprompter script for the requested format + topic.

Reads the format profile (``formats/<name>.md``) for length and beat budget, reads any
product memory for terminology and URLs, and produces a reviewable ``script.md`` in the
working dir.

Each format has a budget:

    Format         Default duration   Beat structure                    Words (at 150 wpm)
    reel           60s                hook → promise → demo → CTA       ~150
    podcast_clip   60-90s             selected span; no script needed   n/a
    tutorial       4-10min            intro → setup → walk → recap      600-1500
    explainer      90-180s            hook → context → demo → CTA       ~225-450
    square         30s                short hook + one promise          ~75

Inline annotations the user can edit:
    [pause-500ms]            → TTS inserts pause
    [emphasize: word]        → TTS emphasis + caption highlight + zoom punch
    [overlay: concept]       → animation sub-agent renders an overlay
    [show: <feature/url>]    → screen recording target for that beat
    [voice: alloy]           → override TTS voice for one block

Usage:
    uv run python helpers/script.py <format> <topic> [--duration 60] [--out script.md]

PHASE: P4
"""
import argparse
import sys
from pathlib import Path


def generate(format_name: str, topic: str, duration: int, out: Path) -> Path:
    """Generate a script. Returns ``out``.

    TODO(P4): read formats/<name>.md, compute word budget per beat, call LLM (or write
    directly when running inside Claude Code), produce script.md with inline annotations.
    """
    raise NotImplementedError("P4 — implement script generation")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("format", choices=["reel", "podcast_clip", "tutorial", "explainer", "square"])
    ap.add_argument("topic")
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--out", type=Path, default=Path("script.md"))
    args = ap.parse_args()
    generate(args.format, args.topic, args.duration, args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
