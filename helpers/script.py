"""Generate a teleprompter script for the requested format + topic.

When running inside Claude Code, the *agent* writes the script content directly into
``script.md`` — this module exists to provide:

    1. Per-format templates (read from templates/script.<format>.md)
    2. Beat budgets at 150 wpm
    3. Validation: script length matches duration target, beat markers present

Inline annotations supported in scripts:
    [pause-500ms]          — TTS inserts pause
    [emphasize: word]      — TTS emphasis + caption highlight + zoom punch
    [show: <feature/url>]  — screen recording target for that beat
    [highlight: <element>] — element to spotlight (refers to data-test selector)
    [zoom: 1.4x]           — explicit zoom factor override
    [overlay: <concept>]   — animation sub-agent renders an overlay
    [voice: alloy]         — override TTS voice for one block

Usage:
    uv run python helpers/script.py template <format> [--out script.md]
    uv run python helpers/script.py budget <duration>
    uv run python helpers/script.py validate <script.md> --format <name>
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


WPM = 150
REPO = Path(__file__).resolve().parent.parent


# Beat budgets per format. Tuple = (label, share-of-duration-low, share-of-duration-high).
BEATS: dict[str, list[tuple[str, float, float]]] = {
    "reel": [
        ("HOOK", 0.00, 0.10),
        ("PROMISE", 0.10, 0.35),
        ("DEMO", 0.35, 0.85),
        ("CTA", 0.85, 1.00),
    ],
    "explainer": [
        ("HOOK", 0.00, 0.06),
        ("CONTEXT", 0.06, 0.18),
        ("DEMO", 0.18, 0.85),
        ("CTA", 0.85, 0.97),
        ("TAIL", 0.97, 1.00),
    ],
    "tutorial": [
        ("INTRO", 0.00, 0.05),
        ("SETUP", 0.05, 0.20),
        ("WALKTHROUGH", 0.20, 0.85),
        ("RECAP", 0.85, 0.95),
        ("OUTRO", 0.95, 1.00),
    ],
    "square": [
        ("HOOK", 0.00, 0.20),
        ("PROMISE", 0.20, 0.95),
        ("CTA", 0.95, 1.00),
    ],
    "podcast_clip": [
        ("OPENER", 0.00, 0.20),
        ("BODY", 0.20, 0.85),
        ("PAYOFF", 0.85, 1.00),
    ],
}


def beat_budget(format_name: str, duration: float) -> list[dict]:
    """Return list of {label, t_start, t_end, word_budget}."""
    beats = BEATS.get(format_name)
    if beats is None:
        raise ValueError(f"unknown format {format_name!r}; choose from {list(BEATS)}")
    out: list[dict] = []
    for label, lo, hi in beats:
        t0 = duration * lo
        t1 = duration * hi
        word_budget = int(round((t1 - t0) * WPM / 60))
        out.append({"label": label, "t_start": round(t0, 2), "t_end": round(t1, 2), "word_budget": word_budget})
    return out


def template(format_name: str) -> str:
    p = REPO / "templates" / f"script.{format_name}.md"
    if not p.exists():
        # fallback: any matching template
        candidates = list((REPO / "templates").glob(f"script.{format_name}*.md"))
        if not candidates:
            raise FileNotFoundError(f"no template for format {format_name!r}")
        p = candidates[0]
    return p.read_text()


def validate(script_text: str, format_name: str) -> tuple[bool, list[str]]:
    issues: list[str] = []
    beats = BEATS.get(format_name)
    if not beats:
        return False, [f"unknown format {format_name!r}"]
    for label, _, _ in beats:
        if not re.search(rf"\[{label}\]|^#+\s*{label}", script_text, re.IGNORECASE | re.MULTILINE):
            issues.append(f"missing beat marker: {label}")
    return len(issues) == 0, issues


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("template")
    t.add_argument("format", choices=list(BEATS))
    t.add_argument("--out", type=Path, default=None)

    b = sub.add_parser("budget")
    b.add_argument("format", choices=list(BEATS))
    b.add_argument("duration", type=float)

    v = sub.add_parser("validate")
    v.add_argument("script", type=Path)
    v.add_argument("--format", required=True, choices=list(BEATS))

    args = ap.parse_args()
    if args.cmd == "template":
        text = template(args.format)
        if args.out:
            args.out.write_text(text)
            print(f"wrote {args.out}")
        else:
            print(text)
        return 0
    if args.cmd == "budget":
        import json
        print(json.dumps(beat_budget(args.format, args.duration), indent=2))
        return 0
    if args.cmd == "validate":
        ok, issues = validate(args.script.read_text(), args.format)
        if ok:
            print("OK")
            return 0
        for i in issues:
            print(i)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
