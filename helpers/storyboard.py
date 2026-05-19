"""Map a script's beats to recording shots.

Parses ``[show: ...]``, ``[highlight: ...]``, ``[zoom: ...]`` annotations from a script,
matches each beat against a product memory's URL map, and emits a shotlist.json.

Usage:
    uv run python helpers/storyboard.py <script.md> --format explainer
        [--memory <path-to-product-memory.md>] [--out work/shotlist.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


# Annotations the script can contain
SHOW_RE      = re.compile(r"\[show:\s*([^\]]+)\]", re.IGNORECASE)
HIGHLIGHT_RE = re.compile(r"\[highlight:\s*([^\]]+)\]", re.IGNORECASE)
ZOOM_RE      = re.compile(r"\[zoom:\s*([\d.]+)x?\]", re.IGNORECASE)
OVERLAY_RE   = re.compile(r"\[overlay:\s*([^\]]+)\]", re.IGNORECASE)
TIMESTAMP_RE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def _parse_url_map(memory_text: str) -> dict[str, str]:
    """Find lines like `- Feature → https://...` in a product memory file."""
    urls: dict[str, str] = {}
    for line in memory_text.splitlines():
        m = re.search(r"^-\s+(.+?)\s*(?:→|->|:)\s*(https?://\S+)", line)
        if m:
            urls[m.group(1).strip().lower()] = m.group(2).strip()
    return urls


def build(script_md: Path, format_name: str, memory_paths: list[Path], out: Path) -> Path:
    text = script_md.read_text()
    url_map: dict[str, str] = {}
    for mp in memory_paths:
        if mp.exists():
            url_map.update(_parse_url_map(mp.read_text()))

    shots: list[dict] = []
    # Split script into beat-sections by timestamp markers
    timestamps = [(m.start(), float(m.group(1)) * 60 + float(m.group(2)))
                  for m in TIMESTAMP_RE.finditer(text)]
    spans: list[tuple[int, int, float]] = []
    for i, (pos, t) in enumerate(timestamps):
        next_t = timestamps[i + 1][1] if i + 1 < len(timestamps) else t + 5.0
        next_pos = timestamps[i + 1][0] if i + 1 < len(timestamps) else len(text)
        spans.append((pos, next_pos, t))

    for i, (s, e, t) in enumerate(spans):
        block = text[s:e]
        show_m = SHOW_RE.search(block)
        if not show_m:
            continue
        target = show_m.group(1).strip()
        url = url_map.get(target.lower(), target if target.startswith("http") else "")
        highlight_m = HIGHLIGHT_RE.search(block)
        zoom_m = ZOOM_RE.search(block)
        overlay_m = OVERLAY_RE.search(block)
        next_t = spans[i + 1][2] if i + 1 < len(spans) else t + 5.0
        shots.append({
            "beat_id": f"B{i + 1:02d}",
            "vo_span": [round(t, 2), round(next_t, 2)],
            "vo_text": block.strip()[:200],
            "source": "browser" if url else "none",
            "url": url,
            "target_selector": highlight_m.group(1).strip() if highlight_m else None,
            "post": {
                "highlight": highlight_m.group(1).strip() if highlight_m else None,
                "zoom_to": highlight_m.group(1).strip() if highlight_m else None,
                "zoom_factor": float(zoom_m.group(1)) if zoom_m else 1.0,
                "cursor": "smooth_to_target" if highlight_m else None,
            },
            "overlay": overlay_m.group(1).strip() if overlay_m else None,
        })

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(shots, indent=2))
    print(f"[storyboard] wrote {out} ({len(shots)} shots)", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=Path)
    ap.add_argument("--format", required=True)
    ap.add_argument("--memory", action="append", type=Path, default=[])
    ap.add_argument("--out", type=Path, default=Path("work/shotlist.json"))
    args = ap.parse_args()
    build(args.script, args.format, args.memory, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
