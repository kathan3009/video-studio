"""Format-aware caption styling — wraps scripts/srt_to_ass.py with per-format presets.

Style profiles (keyed by format):

    reel_pop_3word     — Helvetica Bold 64, white, thin black outline, Alignment 5 (mid-seam)
                         3-word UPPERCASE chunks. Static.
    podcast_2word_pop  — Inter Black 72, lower-third, 2-word UPPERCASE chunks, pop-in
                         scale 1.0→1.05 per chunk. Speaker-colored fill.
    tutorial_line      — Inter 48, bottom-bar 40px, sentence case, full-line, plain fade.
    explainer_karaoke  — Helvetica 56, lower-third, 1-line, sentence case, active word
                         in amber (\k tags).
    square_center      — Helvetica Bold 60, center-frame (Alignment 5), 3-word UPPERCASE.

Each profile maps to an arg-set passed to scripts/srt_to_ass.py.

Usage:
    uv run python helpers/caption_style.py build <refined.srt> --profile reel_pop_3word
        [--speakers S0=#fff,S1=#ccc] [--out work/source.ass]

PHASE: P2 (profiles + karaoke), P3 (speaker-aware podcast styling, multilingual)
"""
import argparse
import sys
from pathlib import Path


PROFILES = {
    "reel_pop_3word": {"chunk": 3, "fontsize": 64, "case": "upper", "align": 5},
    "podcast_2word_pop": {"chunk": 2, "fontsize": 72, "case": "upper", "align": 2, "pop_in": True, "speaker_color": True},
    "tutorial_line": {"chunk": 0, "fontsize": 48, "case": "sentence", "align": 2, "line_mode": True},
    "explainer_karaoke": {"chunk": 0, "fontsize": 56, "case": "sentence", "align": 2, "line_mode": True, "karaoke": True, "highlight_color": "&H000AD6FF"},
    "square_center": {"chunk": 3, "fontsize": 60, "case": "upper", "align": 5},
}


def build(srt_path: Path, profile: str, out: Path, speaker_colors: dict | None = None) -> Path:
    """Build an ASS subtitle file from a refined SRT using ``profile``.

    TODO(P2):
    - Load profile spec
    - Call srt_to_ass.py with profile-derived args (or import its functions directly)
    - For karaoke profile: read .words.json, emit \\k tags per word
    - For pop_in: emit \\t() transition tags
    - For speaker_color: read speaker labels, vary PrimaryColour per cue
    """
    raise NotImplementedError("P2 — implement profile-driven caption build")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("srt", type=Path)
    ap.add_argument("--profile", required=True, choices=list(PROFILES))
    ap.add_argument("--speakers", default=None, help="e.g. S0=#fff,S1=#ccc")
    ap.add_argument("--out", type=Path, default=Path("work/captions.ass"))
    args = ap.parse_args()
    speakers = None
    if args.speakers:
        speakers = dict(kv.split("=", 1) for kv in args.speakers.split(","))
    build(args.srt, args.profile, args.out, speakers)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
