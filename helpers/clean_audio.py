"""Clean audio before transcription / mixing — fast path via ffmpeg.

Default cleanup chain (no heavy ML deps):
    1. highpass=80 — remove mic rumble below 80 Hz
    2. anlmdn — non-local-means denoise (lightweight, no model file)
    3. afftdn (--strong) — FFT-based denoise (more aggressive, slower)
    4. dynaudnorm — gentle dynamic range normalization

For aggressive cleanup (--isolate-vocals), shell out to demucs if installed (heavy ML
download on first run). Falls back to ffmpeg-only if demucs missing.

Usage:
    uv run python helpers/clean_audio.py <input> [--out <path>] [--strong] [--isolate-vocals]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
if not Path(FFMPEG).exists():
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def clean(src: Path, dst: Path, strong: bool = False, isolate_vocals: bool = False) -> Path:
    """Clean audio. Returns ``dst``."""
    dst.parent.mkdir(parents=True, exist_ok=True)

    if isolate_vocals and shutil.which("demucs"):
        # demucs writes to a directory; we'll use a temp dir then pull vocals.wav
        tmp = dst.parent / "_demucs"
        tmp.mkdir(exist_ok=True)
        subprocess.run(
            ["demucs", "--two-stems=vocals", "-o", str(tmp), str(src)],
            check=True,
        )
        # demucs/<model>/<stem>/vocals.wav
        vocals = next(tmp.rglob("vocals.wav"), None)
        if vocals:
            src = vocals  # downstream filter chain operates on isolated vocals

    chain = ["highpass=f=80"]
    if strong:
        chain.append("afftdn=nr=12:nf=-25")
    chain.append("anlmdn=s=0.0006:p=0.002:r=0.002")
    chain.append("dynaudnorm=p=0.95:m=10:s=12")
    chain.append("loudnorm=I=-16:LRA=11:TP=-1.5")
    af = ",".join(chain)

    cmd = [FFMPEG, "-y", "-i", str(src), "-af", af, "-c:a", "aac", "-b:a", "192k", str(dst)]
    print(f"[clean_audio] {af}", file=sys.stderr)
    subprocess.run(cmd, check=True, capture_output=True)
    return dst


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--strong", action="store_true")
    ap.add_argument("--isolate-vocals", action="store_true")
    args = ap.parse_args()
    out = args.out or args.input.with_stem(args.input.stem + ".cleaned").with_suffix(".m4a")
    clean(args.input, out, args.strong, args.isolate_vocals)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
