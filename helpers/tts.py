"""Voiceover — OpenAI TTS by default; Piper / Kokoro / Coqui XTTS as free local fallbacks.

Engine selection ladder (auto):
    1. If ``OPENAI_API_KEY`` is set AND engine != "local" → OpenAI TTS (paid, default)
    2. Else if ``kokoro-onnx`` model is downloaded → Kokoro (free, ~ElevenLabs quality)
    3. Else → Piper (free, fast, decent)

Voice cloning:
    Set engine="xtts" with reference_audio=<30s wav> → Coqui XTTS-v2 (free, slow first run)

Usage (CLI):
    uv run python helpers/tts.py <script.md> [--voice nova] [--engine openai|kokoro|piper|xtts]
                                [--reference-audio <path>] [--out vo.wav]

Usage (programmatic):
    from helpers.tts import synthesize
    synthesize("Hello world.", out=Path("vo.wav"), voice="nova", engine="auto")

Script format support:
    Plain text         → straight TTS
    Markdown w/ markers→ supports [pause-500ms], [emphasize: word], [voice: alloy] inline tags

PHASE: P4
"""
import argparse
import os
import sys
from pathlib import Path


def synthesize(
    text: str,
    out: Path,
    voice: str = "nova",
    engine: str = "auto",
    reference_audio: Path | None = None,
) -> Path:
    """Synthesize ``text`` to ``out``. Returns ``out``.

    TODO(P4):
    - Resolve engine ('auto' → openai if key present, else kokoro/piper)
    - Parse [pause-Xms] / [emphasize:...] / [voice:...] markers from text
    - Generate audio chunks, concatenate with silence padding for pauses
    - Apply loudnorm to -16 LUFS before saving
    """
    raise NotImplementedError("P4 — implement TTS")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=Path)
    ap.add_argument("--voice", default=os.environ.get("OPENAI_TTS_VOICE", "nova"))
    ap.add_argument("--engine", default="auto", choices=["auto", "openai", "kokoro", "piper", "xtts"])
    ap.add_argument("--reference-audio", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=Path("vo.wav"))
    args = ap.parse_args()
    synthesize(args.script.read_text(), args.out, args.voice, args.engine, args.reference_audio)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
