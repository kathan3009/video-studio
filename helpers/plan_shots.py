"""Convert a shotlist.json into per-source recording commands.

Browser shots  → emit a plan.json for scripts/record_pages.js
Desktop shots  → emit a plan.sh for scripts/record_desktop.sh
Terminal shots → emit a plan.sh for scripts/record_terminal.sh
Mobile shots   → emit a plan.sh for scripts/record_mobile.sh

Then run them. Each capture saves a clean clip (no annotations) + a metadata.json with
element bounding boxes so post-processing can highlight / zoom / cursor-target.

Usage:
    uv run python helpers/plan_shots.py work/shotlist.json [--auth-creds <prompt>]

PHASE: P1
"""
import argparse
import sys
from pathlib import Path


def plan(shotlist: Path, work_dir: Path) -> dict:
    """Produce per-source plans + run the capture scripts. Returns a summary.

    TODO(P1):
    - Group shots by source
    - For browser shots: build a record_pages.js plan.json (preserving auth + danger
      button discipline), invoke via subprocess
    - For others: stubs in P3
    """
    raise NotImplementedError("P1 — implement shot planning + capture orchestration")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("shotlist", type=Path)
    ap.add_argument("--work-dir", type=Path, default=Path("work"))
    args = ap.parse_args()
    result = plan(args.shotlist, args.work_dir)
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
