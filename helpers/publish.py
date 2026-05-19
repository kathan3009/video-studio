"""Publish bundle — finalize the ``edit/`` directory with all artifacts the user needs.

Inputs:
    edit/final.mp4         — the rendered master
    work/edl.json
    work/source.refined.srt
    project.md             — session memory (music attribution, voice choice, etc.)

Outputs (all in edit/):

    final.mp4              — master (untouched if it's already in the target aspect)
    final_9x16.mp4         — vertical export (if not already)
    final_1x1.mp4          — square export (if not already)
    final_16x9.mp4         — landscape export (if not already)
    caption.instagram.txt  — Instagram caption w/ hashtags, ≤2200 chars
    caption.youtube.txt    — YouTube description w/ chapters
    caption.tiktok.txt     — TikTok caption ≤300 chars, w/ hashtags
    caption.twitter.txt    — Twitter post ≤280 chars
    thumbnail.png          — vision-picked best frame + bold title overlay
    chapters.txt           — YouTube chapter timestamps (for tutorial/explainer)
    attribution.txt        — CC-BY music attribution string to paste in any post

Multi-aspect export: re-crop the master rather than re-render — fast and preserves
quality.

Caption generation: LLM reads script + EDL → produces per-platform copy. Each platform
has different conventions (hashtags placement, length, tone). Never duplicate the script
verbatim — captions are independent copy.

Thumbnail: extract 6 candidate frames evenly spaced through the video, vision-pick the
strongest, overlay a 1-line bold title.

Usage:
    uv run python helpers/publish.py bundle edit/final.mp4 work/edl.json

PHASE: P6
"""
import argparse
import sys
from pathlib import Path


def bundle(rendered: Path, edl: Path, edit_dir: Path | None = None) -> dict:
    """Produce the full publish bundle.

    TODO(P6):
    - Multi-aspect: ffmpeg with appropriate crop/scale per target aspect
    - Per-platform captions: LLM-driven, with hashtag selection from project memory
    - Thumbnail: 6-frame candidate pool → vision pick → PIL title overlay
    - Chapters: read EDL section markers (tutorial/explainer formats) → YouTube format
    - Attribution: read project.md music_attribution field
    """
    raise NotImplementedError("P6 — implement publish bundle")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["bundle"])
    ap.add_argument("rendered", type=Path)
    ap.add_argument("edl", type=Path)
    args = ap.parse_args()
    result = bundle(args.rendered, args.edl)
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
