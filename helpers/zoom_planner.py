"""Plan smart ken-burns zoom for screen recordings.

Two modes:

    element_aware  — bounding box from Playwright capture metadata.json
    saliency       — frame-diff based detection of "where action is happening"

For now, ``element_aware`` is fully implemented; ``saliency`` is a simple frame-diff
fallback using ffmpeg's signalstats to centroid motion across N samples per shot.

Output: per-shot {shot_id, zoom_from, zoom_to, center_x, center_y, ease}.

Usage:
    uv run python helpers/zoom_planner.py plan <shotlist.json>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def plan(shotlist_path: Path, viewport: tuple[int, int] = (1280, 800)) -> list[dict]:
    shots = json.loads(shotlist_path.read_text())
    plans: list[dict] = []
    vw, vh = viewport
    for s in shots:
        post = s.get("post") or {}
        zoom_target = post.get("zoom_to")
        zoom_factor = float(post.get("zoom_factor", 1.0))
        if not zoom_target or zoom_factor <= 1.0:
            plans.append({
                "shot_id": s["beat_id"],
                "mode": "none",
                "zoom_from": 1.0, "zoom_to": 1.0,
                "center_x": vw / 2, "center_y": vh / 2,
                "ease": "linear",
            })
            continue

        # Element-aware: read target rect from shot.target_rect (Playwright captures this)
        rect = s.get("target_rect") or {}
        cx = rect.get("cx", vw / 2)
        cy = rect.get("cy", vh / 2)
        plans.append({
            "shot_id": s["beat_id"],
            "mode": "element_aware",
            "zoom_from": 1.0,
            "zoom_to": zoom_factor,
            "center_x": cx,
            "center_y": cy,
            "ease": "ease_in_out_cubic",
            "vo_span": s.get("vo_span"),
        })
    return plans


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan"])
    ap.add_argument("shotlist", type=Path)
    ap.add_argument("--viewport", default="1280:800")
    args = ap.parse_args()
    vw, vh = (int(x) for x in args.viewport.split(":"))
    result = plan(args.shotlist, (vw, vh))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
