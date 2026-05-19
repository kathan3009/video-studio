"""Refine a raw Whisper SRT — fix brand names, domains, jargon, acronym casing.

When running inside Claude Code, the *agent* does the refinement directly: reads the
raw SRT, reads project memory + working-dir context, rewrites cue text in place
preserving timestamps. This module exists to:

    1. Provide a structured SRT parser/writer the agent can use
    2. Validate a refined SRT (same timestamps, same cue count, no dropped cues)
    3. Optionally call OpenAI for batch refinement when `OPENAI_API_KEY` is set

Usage:
    uv run python helpers/refine_srt.py validate raw.srt refined.srt
    uv run python helpers/refine_srt.py auto <raw.srt> --memory <path.md> [--out refined.srt]
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path


TS_RE = re.compile(
    r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)"
)


@dataclass
class Cue:
    idx: int
    t0: float
    t1: float
    text: str

    @property
    def ts_line(self) -> str:
        return f"{_fmt(self.t0)} --> {_fmt(self.t1)}"


def _to_sec(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def _fmt(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        s += 1
        ms = 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse(srt_text: str) -> list[Cue]:
    out: list[Cue] = []
    block: list[str] = []
    for line in srt_text.splitlines():
        if not line.strip():
            if block:
                _emit(block, out)
                block = []
            continue
        block.append(line)
    if block:
        _emit(block, out)
    return out


def _emit(block: list[str], out: list[Cue]) -> None:
    ts = next((l for l in block if TS_RE.search(l)), None)
    if not ts:
        return
    m = TS_RE.search(ts)
    t0 = _to_sec(*m.group(1, 2, 3, 4))
    t1 = _to_sec(*m.group(5, 6, 7, 8))
    text_lines = [l for l in block if not TS_RE.search(l) and not l.strip().isdigit()]
    text = " ".join(s.strip() for s in text_lines).strip()
    if text:
        out.append(Cue(idx=len(out) + 1, t0=t0, t1=t1, text=text))


def dump(cues: list[Cue]) -> str:
    lines: list[str] = []
    for c in cues:
        lines.append(str(c.idx))
        lines.append(c.ts_line)
        lines.append(c.text)
        lines.append("")
    return "\n".join(lines) + "\n"


def validate(raw_path: Path, refined_path: Path) -> tuple[bool, list[str]]:
    raw = parse(raw_path.read_text())
    ref = parse(refined_path.read_text())
    issues: list[str] = []
    if len(raw) != len(ref):
        issues.append(f"cue count: raw={len(raw)} refined={len(ref)}")
        return False, issues
    for a, b in zip(raw, ref):
        if abs(a.t0 - b.t0) > 0.001 or abs(a.t1 - b.t1) > 0.001:
            issues.append(f"cue {a.idx}: timestamps differ raw=({a.t0:.3f}-{a.t1:.3f}) refined=({b.t0:.3f}-{b.t1:.3f})")
    return len(issues) == 0, issues


def auto_refine(raw_path: Path, memory_md: Path | None, out_path: Path) -> Path:
    """Use OpenAI to refine cues against memory. Requires OPENAI_API_KEY."""
    if not os.environ.get("OPENAI_API_KEY"):
        # Fallback: copy raw → refined unchanged. The agent should do this step in-line.
        out_path.write_text(raw_path.read_text())
        print(
            "[refine] OPENAI_API_KEY not set — copied raw → refined unchanged. "
            "Refine the SRT in-conversation before captions burn.",
            file=sys.stderr,
        )
        return out_path

    from openai import OpenAI

    client = OpenAI()
    cues = parse(raw_path.read_text())
    memory = memory_md.read_text() if memory_md and memory_md.exists() else ""

    sys_prompt = (
        "You refine raw Whisper SRT cues. Fix brand names, domains, acronym casing, "
        "and jargon using the provided product memory. RULES: preserve cue count, "
        "preserve timestamps exactly, do not invent content, do not split/merge cues. "
        "If unsure of a canonical spelling, leave the cue unchanged."
    )
    user_prompt = (
        f"PRODUCT MEMORY:\n{memory}\n\n---\n\nCUES:\n"
        + "\n".join(f"[{c.idx}] {c.text}" for c in cues)
        + "\n\n---\n\nReturn each cue as `[N] <refined text>` on its own line, no extras."
    )

    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )
    text = resp.choices[0].message.content or ""
    fixed: dict[int, str] = {}
    for line in text.splitlines():
        m = re.match(r"\[(\d+)\]\s*(.+)", line.strip())
        if m:
            fixed[int(m.group(1))] = m.group(2).strip()
    for c in cues:
        if c.idx in fixed and fixed[c.idx]:
            c.text = fixed[c.idx]

    out_path.write_text(dump(cues))
    print(f"[refine] wrote {out_path} ({len(fixed)}/{len(cues)} cues refined)", file=sys.stderr)
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("validate")
    v.add_argument("raw", type=Path)
    v.add_argument("refined", type=Path)

    a = sub.add_parser("auto")
    a.add_argument("raw", type=Path)
    a.add_argument("--memory", type=Path, default=None)
    a.add_argument("--out", type=Path, default=None)

    args = ap.parse_args()
    if args.cmd == "validate":
        ok, issues = validate(args.raw, args.refined)
        if ok:
            print("OK")
            return 0
        for i in issues:
            print(i)
        return 1
    if args.cmd == "auto":
        out = args.out or args.raw.with_suffix(".refined.srt")
        if out == args.raw:
            out = args.raw.with_name(args.raw.stem + ".refined.srt")
        auto_refine(args.raw, args.memory, out)
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
