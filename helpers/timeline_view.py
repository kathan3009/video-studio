"""Generate a filmstrip + waveform + word-labels PNG composite for any time range.

The LLM's visual escape hatch. Called only at decision points — ambiguous pauses, retake
comparisons, cut-point sanity, self-eval on rendered output.

Composite layout (top to bottom):
    1. Filmstrip — N evenly-spaced frames from the source
    2. Speaker track — colored bars per speaker (if diarized)
    3. Waveform — RMS energy
    4. Word labels — text below the time axis, sized to fit
    5. Cut-candidate markers — silence gaps > 400ms drawn as vertical lines

Usage:
    uv run python helpers/timeline_view.py <source> <t_start> <t_end> [--out work/tv.png]

PHASE: P1
"""
import argparse
import sys
from pathlib import Path


def render(
    source: Path,
    t_start: float,
    t_end: float,
    words_json: Path | None,
    out: Path,
    frames: int = 8,
) -> Path:
    """Render the timeline_view composite. Returns ``out``.

    TODO(P1):
    - ffmpeg: extract N frames at evenly-spaced times in [t_start, t_end]
    - ffmpeg: render waveform PNG (showwavespic)
    - PIL: stitch into a single composite with axes, word labels, speaker tracks, cut markers
    - Default width 1920, height auto-grow
    """
    raise NotImplementedError("P1 — implement timeline_view composite")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("t_start", type=float)
    ap.add_argument("t_end", type=float)
    ap.add_argument("--words", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=Path("work/timeline_view.png"))
    ap.add_argument("--frames", type=int, default=8)
    args = ap.parse_args()
    out = render(args.source, args.t_start, args.t_end, args.words, args.out, args.frames)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
