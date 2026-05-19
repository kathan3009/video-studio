"""Pack all takes into a single ``takes_packed.md`` for LLM reasoning.

Same format as browser-use/video-use. Target ~12KB total — small enough to fit in context
multiple times, dense enough to plan a full edit from.

Output format:

    ## C0103  (duration: 43.0s, 8 phrases)
      [002.52-005.36] S0 Ninety percent of what a web agent does is wasted.
      [006.08-006.74] S0 We fixed this.

Where:
    C0103     = take id (filename-derived clip id)
    duration  = total length
    8 phrases = number of phrase-level cues after silence-grouping
    [t-t]     = phrase timestamps (relative to take)
    S0        = speaker (if diarized; omitted otherwise)

The LLM uses this file as its primary surface. On-demand visual lookups go through
``timeline_view.py``.

Usage:
    uv run python helpers/pack_takes.py <work_dir>

Reads all <stem>.refined.srt + <stem>.words.json in <work_dir>, writes <work_dir>/takes_packed.md.

PHASE: P1
"""
import argparse
import sys
from pathlib import Path


def pack(work_dir: Path) -> Path:
    """Build takes_packed.md from refined SRTs in work_dir.

    TODO(P1):
    - Find all *.refined.srt files
    - For each, group adjacent cues into phrases (silence gap > 600ms = new phrase)
    - Emit header + phrase lines per take
    - Total budget: ~12KB. If overflow, drop verbatim phrases and replace with [...]
    """
    raise NotImplementedError("P1 — implement transcript packing")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("work_dir", type=Path)
    args = ap.parse_args()
    out = pack(args.work_dir)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
