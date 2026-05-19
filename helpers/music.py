"""Local music library — indexed by mood, BPM, and license at ~/.video-studio/music/.

Library layout (created on first use):

    ~/.video-studio/music/
    ├── index.yaml
    └── tracks/
        └── *.mp3 / *.wav / *.m4a

``index.yaml`` schema (a list):

    - file: voltaic-driving.mp3
      mood: [high-energy, electronic, tech-demo]
      bpm: 128
      key: A minor
      license: CC-BY-4.0
      attribution: "Voltaic Drive by ArtistX — CC BY 4.0 — https://..."
      duration: 184
      intro_silence_end: 8.0

Usage:
    uv run python helpers/music.py list [--mood <m>]
    uv run python helpers/music.py select --duration 60 [--mood electronic] [--bpm 120]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import yaml  # type: ignore
except Exception:
    yaml = None


LIB_DIR = Path.home() / ".video-studio" / "music"
INDEX = LIB_DIR / "index.yaml"


def _load_index() -> list[dict]:
    if not INDEX.exists():
        return []
    if yaml is None:
        raise RuntimeError("pyyaml not installed — `uv pip install pyyaml`")
    return yaml.safe_load(INDEX.read_text()) or []


def bootstrap(source_dir: Path, default_mood: list[str] | None = None) -> Path:
    """Scan a directory of audio files and populate ~/.video-studio/music/index.yaml.

    Probes each track with ffprobe for duration, attempts BPM detection with librosa
    if installed, and writes an index entry. Files are symlinked into ~/.video-studio/
    music/tracks/ so the user's source dir isn't moved.
    """
    if yaml is None:
        raise RuntimeError("pyyaml required: uv pip install pyyaml")
    import shutil
    import subprocess

    ffprobe = "/opt/homebrew/opt/ffmpeg-full/bin/ffprobe"
    if not Path(ffprobe).exists():
        ffprobe = shutil.which("ffprobe") or "ffprobe"

    tracks_dir = LIB_DIR / "tracks"
    tracks_dir.mkdir(parents=True, exist_ok=True)
    default_mood = default_mood or ["uncategorized"]

    entries: list[dict] = list(_load_index())
    existing_files = {e.get("file") for e in entries}

    for ext in ("*.mp3", "*.wav", "*.m4a", "*.flac", "*.ogg"):
        for src in source_dir.glob(ext):
            link = tracks_dir / src.name
            if not link.exists():
                try:
                    link.symlink_to(src.resolve())
                except OSError:
                    shutil.copy2(src, link)
            if src.name in existing_files:
                continue
            # Duration
            try:
                dur = float(subprocess.run(
                    [ffprobe, "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=nw=1:nk=1", str(src)],
                    capture_output=True, text=True, check=True,
                ).stdout.strip())
            except Exception:
                dur = 0.0
            # BPM (best-effort)
            bpm = None
            try:
                import librosa  # type: ignore
                y, sr = librosa.load(str(src), sr=22050, mono=True, duration=60.0)
                tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
                bpm = int(float(tempo) if hasattr(tempo, '__float__') else float(tempo[0]))
            except Exception:
                pass
            entry = {
                "file": src.name,
                "mood": list(default_mood),
                "duration": round(dur, 2),
                "bpm": bpm,
                "intro_silence_end": 0.0,
                "license": "unknown",
                "attribution": f"{src.stem} — paste attribution here if CC-BY",
            }
            entries.append(entry)

    INDEX.write_text(yaml.safe_dump(entries, sort_keys=False))
    print(f"[music] bootstrapped {INDEX} ({len(entries)} tracks)")
    return INDEX


def select(mood: str | None, duration: float, bpm: int | None = None) -> dict | None:
    tracks = _load_index()
    eligible = [
        t for t in tracks
        if (mood is None or any(mood.lower() in m.lower() for m in (t.get("mood") or [])))
        and float(t.get("duration", 0)) >= duration + (t.get("intro_silence_end", 0))
    ]
    if not eligible:
        return None
    if bpm is None:
        return eligible[0]
    return min(eligible, key=lambda t: abs(int(t.get("bpm", 0)) - bpm))


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list")
    l.add_argument("--mood", default=None)
    s = sub.add_parser("select")
    s.add_argument("--mood", default=None)
    s.add_argument("--duration", type=float, required=True)
    s.add_argument("--bpm", type=int, default=None)
    b = sub.add_parser("bootstrap")
    b.add_argument("source_dir", type=Path)
    b.add_argument("--mood", default="uncategorized", help="comma-separated mood tags applied to all tracks")
    args = ap.parse_args()
    if args.cmd == "bootstrap":
        moods = [m.strip() for m in args.mood.split(",")]
        bootstrap(args.source_dir, moods)
        return 0
    if args.cmd == "list":
        tracks = _load_index()
        if args.mood:
            tracks = [t for t in tracks if any(args.mood.lower() in m.lower() for m in (t.get("mood") or []))]
        print(json.dumps(tracks, indent=2))
        return 0
    if args.cmd == "select":
        result = select(args.mood, args.duration, args.bpm)
        print(json.dumps(result, indent=2))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
