"""Map a script's beats to recording shots — what to capture, when, where.

Reads:
    - <cwd>/script.md (the user-reviewed teleprompter script)
    - Product memory (~/.claude/projects/<slug>/memory/*-memory.md) for URL map + danger
      buttons + auth flow
    - Format profile (formats/<name>.md) for layout / shot vocabulary

Emits:
    work/shotlist.json — one shot per VO beat, with target page, element, action, post-FX.

Shot schema (canonical):
    {
      "beat_id": "B07",
      "vo_span": [23.4, 28.1],
      "vo_text": "click on findings to drill into each vulnerability",
      "source": "browser",          # browser | desktop | terminal | mobile | none
      "url": "https://app.example.com/findings",
      "action": "click_then_hover", # noop | scroll_down | click | hover | type | sequence
      "target_selector": "[data-test=findings-row]:first-child",
      "post": {
        "highlight": "target_selector",
        "zoom_to": "target_selector",
        "zoom_factor": 1.4,
        "cursor": "smooth_to_target"
      }
    }

Usage:
    uv run python helpers/storyboard.py <script.md> --format explainer --memory <path>

PHASE: P1 (browser-only shots) → P3 (desktop/terminal/mobile)
"""
import argparse
import sys
from pathlib import Path


def build(script_md: Path, format_name: str, memory_paths: list[Path], out: Path) -> Path:
    """Build shotlist.json from script + memory. Returns ``out``.

    TODO(P1):
    - Parse script.md (look for [show:...] annotations, plus inferred mentions)
    - Match each beat to a URL in product memory
    - Compose action + target_selector + post-FX from format profile defaults
    """
    raise NotImplementedError("P1 — implement storyboard build")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=Path)
    ap.add_argument("--format", required=True)
    ap.add_argument("--memory", action="append", type=Path, default=[])
    ap.add_argument("--out", type=Path, default=Path("work/shotlist.json"))
    args = ap.parse_args()
    build(args.script, args.format, args.memory, args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
