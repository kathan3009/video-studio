"""Convert a shotlist.json into per-source recording commands.

Browser shots  → emit a plan.json + invoke scripts/record_pages.js
Desktop shots  → invoke scripts/record_desktop.sh per shot
Terminal shots → invoke scripts/record_terminal.sh per shot
Mobile shots   → invoke scripts/record_mobile.sh per shot

Usage:
    uv run python helpers/plan_shots.py <shotlist.json> [--work-dir work] [--auth <auth.json>]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parent.parent


def plan(shotlist_path: Path, work_dir: Path, auth_path: Path | None = None) -> dict:
    shots = json.loads(shotlist_path.read_text())
    work_dir.mkdir(parents=True, exist_ok=True)

    # Group browser shots into a single record_pages.js plan
    browser_shots = [s for s in shots if s["source"] == "browser" and s.get("url")]
    summary: dict[str, list[str]] = {"browser": [], "desktop": [], "terminal": [], "mobile": []}

    if browser_shots:
        captures = []
        for s in browser_shots:
            dur = s["vo_span"][1] - s["vo_span"][0] + 1.5
            captures.append({
                "label": s["beat_id"],
                "url": s["url"],
                "auth": bool(s.get("auth")),
                "duration": max(3.0, round(dur, 1)),
                "scroll": "none" if s.get("post", {}).get("zoom_to") else "down",
                "wait": 2.5,
            })
        plan_json = {
            "outDir": str(work_dir),
            "viewport": [1280, 800],
            "captures": captures,
        }
        if auth_path and auth_path.exists():
            plan_json["auth"] = json.loads(auth_path.read_text())
        plan_path = work_dir / "browser_plan.json"
        plan_path.write_text(json.dumps(plan_json, indent=2))

        print(f"[plan_shots] invoking record_pages.js with {len(captures)} captures", file=sys.stderr)
        rec_js = REPO / "scripts" / "record_pages.js"
        try:
            subprocess.run(["node", str(rec_js), str(plan_path)], check=True)
            summary["browser"] = [c["label"] for c in captures]
        except subprocess.CalledProcessError as e:
            print(f"[plan_shots] browser capture failed: {e}", file=sys.stderr)

    # Other sources — TODO(P3): wire desktop/terminal/mobile capture
    for s in shots:
        if s["source"] in ("desktop", "terminal", "mobile") and s["source"] != "browser":
            summary[s["source"]].append(s["beat_id"])

    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("shotlist", type=Path)
    ap.add_argument("--work-dir", type=Path, default=Path("work"))
    ap.add_argument("--auth", type=Path, default=None)
    args = ap.parse_args()
    result = plan(args.shotlist, args.work_dir, args.auth)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
