"""Pack refined transcripts into a single ``takes_packed.md`` for LLM reasoning.

Output format (same as video-use):

    ## C0001  source.mov  (duration: 56.84s, 9 phrases)
      [002.52-005.36] Ninety percent of what a web agent does is wasted.
      [006.08-006.74] We fixed this.

Phrases are derived by grouping adjacent SRT cues that have small inter-cue gaps
(default: < 600ms gap → same phrase).

Usage:
    uv run python helpers/pack_takes.py <work_dir> [--out work/takes_packed.md]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from helpers.refine_srt import parse as parse_srt


def _pack_take(take_id: str, srt_path: Path, gap_thresh: float = 0.6) -> tuple[str, dict]:
    cues = parse_srt(srt_path.read_text())
    if not cues:
        return "", {"id": take_id, "phrases": 0, "duration": 0.0}

    # Group into phrases by inter-cue gap
    phrases: list[tuple[float, float, str]] = []
    cur_start = cues[0].t0
    cur_end = cues[0].t1
    cur_text = cues[0].text
    for prev, c in zip(cues, cues[1:]):
        gap = c.t0 - prev.t1
        if gap > gap_thresh:
            phrases.append((cur_start, cur_end, cur_text))
            cur_start, cur_end, cur_text = c.t0, c.t1, c.text
        else:
            cur_end = c.t1
            cur_text = (cur_text + " " + c.text).strip()
    phrases.append((cur_start, cur_end, cur_text))

    duration = cues[-1].t1
    lines = [f"## {take_id}  {srt_path.stem}  (duration: {duration:.2f}s, {len(phrases)} phrases)"]
    for t0, t1, text in phrases:
        lines.append(f"  [{t0:06.2f}-{t1:06.2f}] {text}")
    body = "\n".join(lines)

    return body, {"id": take_id, "source": srt_path.stem, "phrases": len(phrases), "duration": duration}


def pack(work_dir: Path, out: Path | None = None) -> Path:
    """Build takes_packed.md from refined SRTs in ``work_dir``."""
    work_dir = work_dir.resolve()
    out = out or (work_dir / "takes_packed.md")

    srts = sorted(work_dir.glob("*.refined.srt"))
    if not srts:
        # fall back to *.srt if no refined exist
        srts = sorted(work_dir.glob("*.srt"))

    if not srts:
        raise SystemExit(f"no SRTs found in {work_dir}")

    bodies: list[str] = []
    meta: list[dict] = []
    for i, srt in enumerate(srts, 1):
        body, m = _pack_take(f"C{i:04d}", srt)
        if body:
            bodies.append(body)
            meta.append(m)

    header = (
        "# takes_packed\n\n"
        "Word-level transcripts grouped into phrases. Used as the LLM's primary editing\n"
        "surface. For per-take visual lookups, call `helpers/timeline_view.py`.\n\n"
        "Phrase groupings: SRT cues with <600ms gap belong to the same phrase.\n\n"
        "---\n"
    )
    out.write_text(header + "\n".join(bodies) + "\n")

    # Also write metadata JSON for downstream tooling
    meta_path = out.with_suffix(".json")
    meta_path.write_text(json.dumps(meta, indent=2))

    size_kb = out.stat().st_size / 1024
    print(f"[pack] wrote {out} ({size_kb:.1f} KB, {len(bodies)} takes)", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("work_dir", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    pack(args.work_dir, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
