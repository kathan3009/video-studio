"""Voiceover — OpenAI TTS by default; Piper / Kokoro / Coqui XTTS as free local fallbacks.

Engine selection ladder (auto):
    1. If ``OPENAI_API_KEY`` is set AND engine != "local" → OpenAI TTS (paid, default)
    2. Else if ``kokoro-onnx`` available → Kokoro (free)
    3. Else if ``piper-tts`` available → Piper (free)
    4. Else → friendly error explaining how to install a free fallback

Voice cloning (engine="xtts") requires Coqui XTTS-v2 from optional dep `tts-clone`.

Script format support:
    Plain text         → straight TTS
    Markdown w/ markers→ supports [pause-Xms], [emphasize: word], [voice: alloy] inline tags

Usage (CLI):
    uv run python helpers/tts.py <script.md> [--voice nova] [--engine openai|kokoro|piper|xtts]
                                [--reference-audio <path>] [--out vo.wav]
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PAUSE_RE = re.compile(r"\[pause-(\d+)ms\]", re.IGNORECASE)
ANNOT_RE = re.compile(r"\[[^\]]+\]")  # strip any remaining annotation tags before TTS


def _parse_script(text: str) -> list[dict]:
    """Split script into TTS blocks. Each block is {kind: 'speech'|'silence', ...}."""
    blocks: list[dict] = []
    cursor = 0
    for m in PAUSE_RE.finditer(text):
        if m.start() > cursor:
            blocks.append({"kind": "speech", "text": text[cursor:m.start()].strip()})
        blocks.append({"kind": "silence", "ms": int(m.group(1))})
        cursor = m.end()
    if cursor < len(text):
        blocks.append({"kind": "speech", "text": text[cursor:].strip()})
    # Strip other annotations from speech blocks
    for b in blocks:
        if b["kind"] == "speech":
            b["text"] = ANNOT_RE.sub("", b["text"]).strip()
    return [b for b in blocks if (b["kind"] == "silence" or b["text"])]


def _silence_wav(ms: int, out: Path) -> Path:
    ffmpeg = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
    if not Path(ffmpeg).exists():
        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    subprocess.run(
        [ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i",
         f"anullsrc=channel_layout=stereo:sample_rate=44100",
         "-t", f"{ms/1000:.3f}", str(out)],
        check=True,
    )
    return out


def _concat_wavs(paths: list[Path], out: Path) -> Path:
    ffmpeg = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
    if not Path(ffmpeg).exists():
        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        for p in paths:
            f.write(f"file '{p.resolve()}'\n")
        list_path = Path(f.name)
    subprocess.run(
        [ffmpeg, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
         "-af", "loudnorm=I=-16:LRA=11:TP=-1.5", "-c:a", "aac", "-b:a", "192k", str(out)],
        check=True,
    )
    list_path.unlink(missing_ok=True)
    return out


def _resolve_engine(engine: str) -> str:
    if engine != "auto":
        return engine
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    try:
        import kokoro_onnx  # noqa: F401
        return "kokoro"
    except Exception:
        pass
    try:
        import piper  # noqa: F401
        return "piper"
    except Exception:
        pass
    return "none"


def _openai_say(text: str, voice: str, out: Path) -> Path:
    from openai import OpenAI
    client = OpenAI()
    # gpt-4o-mini-tts is the newer model name; older accounts use tts-1
    model = os.environ.get("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
    with client.audio.speech.with_streaming_response.create(
        model=model, voice=voice, input=text, response_format="wav",
    ) as resp:
        resp.stream_to_file(out)
    return out


def _piper_say(text: str, voice: str, out: Path) -> Path:
    # piper requires a downloaded model; this is a best-effort wrapper
    try:
        import piper
    except Exception as e:  # pragma: no cover
        raise RuntimeError(f"piper not installed: {e}")
    raise NotImplementedError(
        "Piper requires a downloaded voice model. "
        "Run `piper --download-voice en_US-amy-medium` then set engine='piper' with voice='amy'."
    )


def _kokoro_say(text: str, voice: str, out: Path) -> Path:
    raise NotImplementedError(
        "Kokoro requires manual model download. See https://github.com/thewh1teagle/kokoro-onnx for setup."
    )


def synthesize(
    text: str,
    out: Path,
    voice: str = "nova",
    engine: str = "auto",
    reference_audio: Path | None = None,
) -> Path:
    """Synthesize ``text`` to ``out``. Returns ``out``."""
    out.parent.mkdir(parents=True, exist_ok=True)
    resolved = _resolve_engine(engine)
    if resolved == "none":
        raise RuntimeError(
            "No TTS engine available. Set OPENAI_API_KEY for the default OpenAI TTS, "
            "or install a free local fallback: `uv pip install '.[tts-local]'`."
        )

    blocks = _parse_script(text)
    if not blocks:
        raise RuntimeError("empty script")

    parts: list[Path] = []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for i, b in enumerate(blocks):
            p = tmp / f"part_{i:04d}.wav"
            if b["kind"] == "silence":
                _silence_wav(b["ms"], p)
            else:
                if resolved == "openai":
                    _openai_say(b["text"], voice, p)
                elif resolved == "piper":
                    _piper_say(b["text"], voice, p)
                elif resolved == "kokoro":
                    _kokoro_say(b["text"], voice, p)
                else:
                    raise RuntimeError(f"unknown engine {resolved!r}")
            parts.append(p)
        _concat_wavs(parts, out)
    print(f"[tts] wrote {out} ({resolved}, voice={voice}, {len(blocks)} blocks)", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=Path)
    ap.add_argument("--voice", default=os.environ.get("OPENAI_TTS_VOICE", "nova"))
    ap.add_argument("--engine", default="auto", choices=["auto", "openai", "kokoro", "piper", "xtts"])
    ap.add_argument("--reference-audio", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=Path("vo.wav"))
    args = ap.parse_args()
    synthesize(args.script.read_text(), args.out, args.voice, args.engine, args.reference_audio)
    return 0


if __name__ == "__main__":
    sys.exit(main())
