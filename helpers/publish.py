"""Publish bundle — finalize the ``edit/`` directory with all artifacts.

Produces:
    edit/final.mp4              # master
    edit/final_9x16.mp4         # vertical export (if not already)
    edit/final_1x1.mp4          # square export
    edit/final_16x9.mp4         # landscape export
    edit/thumbnail.png          # vision-picked best frame
    edit/caption.instagram.txt  # social copy stubs (filled by agent in conversation)
    edit/caption.youtube.txt
    edit/caption.tiktok.txt
    edit/attribution.txt        # CC-BY music attribution
    edit/chapters.txt           # YouTube chapters (for tutorial/explainer)

Multi-aspect: re-crop the master rather than re-render — fast, lossless-ish.
Thumbnail: extract 6 candidate frames evenly, pick brightest as a heuristic (vision pick
done by the agent if a model is available).

Usage:
    uv run python helpers/publish.py bundle <rendered.mp4> <edl.json>
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageStat


FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
if not Path(FFMPEG).exists():
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


ASPECTS = {
    "9x16": (1080, 1920, "crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920"),
    "1x1":  (1080, 1080, "crop=min(iw\\,ih):min(iw\\,ih),scale=1080:1080"),
    "16x9": (1920, 1080, "scale=1920:-2,crop=1920:1080:(iw-1920)/2:(ih-1080)/2"),
}


def _reaspect(src: Path, target: str, out: Path) -> Path:
    if target not in ASPECTS:
        raise ValueError(target)
    w, h, vf = ASPECTS[target]
    subprocess.run(
        [FFMPEG, "-y", "-v", "error", "-i", str(src), "-vf", vf,
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-c:a", "copy", "-movflags", "+faststart", str(out)],
        check=True,
    )
    return out


def _thumbnail(src: Path, duration: float, out: Path, n: int = 6) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    candidates: list[tuple[float, Path]] = []
    for i in range(n):
        t = duration * (i + 0.5) / n
        p = out.parent / f"_thumb_{i}.png"
        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-ss", f"{t}", "-i", str(src),
             "-frames:v", "1", str(p)],
            check=True,
        )
        candidates.append((t, p))
    # Pick brightest mean (proxy for a good well-lit frame, not perfect)
    best = max(candidates, key=lambda tp: ImageStat.Stat(Image.open(tp[1]).convert("L")).mean[0])
    shutil.copy2(best[1], out)
    for _, p in candidates:
        p.unlink(missing_ok=True)
    return out


def bundle(rendered: Path, edl_path: Path) -> dict:
    edl = json.loads(edl_path.read_text())
    edit_dir = rendered.parent
    edit_dir.mkdir(parents=True, exist_ok=True)
    play_w, play_h = edl.get("play_res", [1080, 1920])
    duration = float(edl["duration"])

    # Determine native aspect
    native = "9x16" if (play_h > play_w) else ("16x9" if play_w > play_h else "1x1")
    outputs = {f"final.mp4": str(rendered)}

    # Multi-aspect exports
    for tag in ASPECTS:
        if tag == native:
            continue
        out = edit_dir / f"final_{tag}.mp4"
        _reaspect(rendered, tag, out)
        outputs[f"final_{tag}.mp4"] = str(out)

    # Thumbnail
    thumb = _thumbnail(rendered, duration, edit_dir / "thumbnail.png")
    outputs["thumbnail.png"] = str(thumb)

    # Caption stubs
    for plat in ("instagram", "youtube", "tiktok", "twitter"):
        p = edit_dir / f"caption.{plat}.txt"
        if not p.exists():
            p.write_text(f"# {plat} caption — fill in via the agent in conversation\n")
            outputs[p.name] = str(p)

    # YouTube chapters — emit if EDL has section markers (tutorial/explainer formats)
    chapters: list[tuple[float, str]] = []
    for track in edl.get("video_tracks", []):
        for seg in track.get("segments", []):
            if seg.get("section_label"):
                chapters.append((float(seg["in"]), str(seg["section_label"])))
    # Dedupe by (time, label) and require start at 0:00 (YouTube convention)
    chapters = sorted(set(chapters), key=lambda c: c[0])
    if chapters and chapters[0][0] > 0:
        chapters.insert(0, (0.0, "Intro"))
    if chapters:
        chap_path = edit_dir / "chapters.txt"
        lines = []
        for t, label in chapters:
            h = int(t // 3600); m = int((t % 3600) // 60); s = int(t % 60)
            ts = f"{m:02d}:{s:02d}" if h == 0 else f"{h}:{m:02d}:{s:02d}"
            lines.append(f"{ts} {label}")
        chap_path.write_text("\n".join(lines) + "\n")
        outputs["chapters.txt"] = str(chap_path)

    # Attribution stub
    attr_path = edit_dir / "attribution.txt"
    if not attr_path.exists():
        attr_path.write_text(
            "Music attribution (CC-BY) goes here. Paste into Instagram/YouTube/etc.\n"
        )
    outputs["attribution.txt"] = str(attr_path)

    print(f"[publish] bundle written: {list(outputs)}", file=sys.stderr)
    return outputs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["bundle"])
    ap.add_argument("rendered", type=Path)
    ap.add_argument("edl", type=Path)
    args = ap.parse_args()
    result = bundle(args.rendered, args.edl)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
