"""Generate a filmstrip + waveform + word-labels PNG composite for any time range.

The LLM's visual escape hatch. Called only at decision points.

Composite layout (top to bottom):
    1. Filmstrip — N evenly-spaced frames from the source
    2. Waveform — full-stereo RMS via ffmpeg showwavespic
    3. Word labels — annotated below the time axis

Usage:
    uv run python helpers/timeline_view.py <source> <t_start> <t_end>
        [--words work/source.words.json] [--out work/tv.png] [--frames 8]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
if not Path(FFMPEG).exists():
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def _extract_frames(src: Path, t0: float, t1: float, n: int, w: int, tmp: Path) -> list[Path]:
    """Extract n evenly-spaced frames between t0 and t1. Returns list of frame paths."""
    out: list[Path] = []
    if t1 <= t0:
        return out
    times = [t0 + (t1 - t0) * (i + 0.5) / n for i in range(n)]
    for i, t in enumerate(times):
        p = tmp / f"f{i:02d}.png"
        subprocess.run(
            [FFMPEG, "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(src),
             "-frames:v", "1", "-vf", f"scale={w}:-2", str(p)],
            check=True,
        )
        out.append(p)
    return out


def _render_waveform(src: Path, t0: float, t1: float, w: int, h: int, tmp: Path) -> Path:
    """Render a waveform PNG via ffmpeg showwavespic."""
    out = tmp / "wave.png"
    subprocess.run(
        [FFMPEG, "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(src),
         "-filter_complex",
         f"[0:a]showwavespic=s={w}x{h}:colors=white|gray:split_channels=0:scale=lin[wave]",
         "-map", "[wave]", "-frames:v", "1", str(out)],
        check=True,
    )
    return out


def render(
    source: Path,
    t_start: float,
    t_end: float,
    words_json: Path | None,
    out: Path,
    frames: int = 8,
    width: int = 1920,
) -> Path:
    """Render the timeline_view composite. Returns ``out``."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        frame_w = width // frames
        frame_h = 0
        frame_paths = _extract_frames(source, t_start, t_end, frames, frame_w, tmp)
        if frame_paths:
            with Image.open(frame_paths[0]) as im0:
                frame_h = im0.height

        wave_h = 200
        wave_path = _render_waveform(source, t_start, t_end, width, wave_h, tmp)

        label_h = 120
        axis_h = 40
        total_h = frame_h + wave_h + axis_h + label_h
        composite = Image.new("RGB", (width, total_h), color=(20, 20, 20))

        # Paste filmstrip
        x = 0
        for fp in frame_paths:
            with Image.open(fp) as im:
                composite.paste(im, (x, 0))
                x += im.width
        # Paste waveform
        with Image.open(wave_path) as im:
            composite.paste(im, (0, frame_h))

        # Draw axis + word labels
        draw = ImageDraw.Draw(composite)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 18)
            font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
        except Exception:
            font = ImageFont.load_default()
            font_small = font

        axis_y = frame_h + wave_h
        draw.line([(0, axis_y), (width, axis_y)], fill=(100, 100, 100), width=1)

        # Axis ticks every 1s
        dur = t_end - t_start
        n_ticks = max(2, int(dur) + 1)
        for k in range(n_ticks + 1):
            t = t_start + k * (dur / n_ticks)
            x = int((t - t_start) / dur * width)
            draw.line([(x, axis_y), (x, axis_y + 8)], fill=(180, 180, 180), width=1)
            draw.text((x + 4, axis_y + 6), f"{t:.1f}s", font=font_small, fill=(200, 200, 200))

        # Word labels
        if words_json and words_json.exists():
            words = json.loads(words_json.read_text())
            words_in_range = [w for w in words if w["start"] >= t_start and w["end"] <= t_end + 0.05]
            label_y = axis_y + axis_h
            for w in words_in_range:
                x = int((w["start"] - t_start) / dur * width)
                # Stagger labels vertically to reduce overlap
                row = (int(x / 80)) % 4
                y = label_y + row * 22
                draw.text((x + 2, y), w["word"], font=font, fill=(255, 220, 100))
                draw.line([(x, label_y - 5), (x, label_y)], fill=(255, 220, 100), width=1)

        # Header text
        draw.text(
            (8, 4),
            f"{source.name}  {t_start:.2f}–{t_end:.2f}s  ({dur:.2f}s)",
            font=font,
            fill=(255, 255, 255),
        )

        composite.save(out, optimize=True)

    print(f"[timeline_view] wrote {out}", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("t_start", type=float)
    ap.add_argument("t_end", type=float)
    ap.add_argument("--words", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=Path("work/timeline_view.png"))
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--width", type=int, default=1920)
    args = ap.parse_args()
    render(args.source, args.t_start, args.t_end, args.words, args.out, args.frames, args.width)
    return 0


if __name__ == "__main__":
    sys.exit(main())
