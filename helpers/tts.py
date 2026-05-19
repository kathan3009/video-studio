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


PIPER_MODEL_DIR = Path.home() / ".video-studio" / "piper-voices"

# Piper voice ID → filename stem on HuggingFace huggingface.co/rhasspy/piper-voices
PIPER_VOICES: dict[str, str] = {
    "amy":     "en_US-amy-medium",
    "ryan":    "en_US-ryan-medium",
    "lessac":  "en_US-lessac-medium",
    "joe":     "en_US-joe-medium",
    "kathleen":"en_US-kathleen-low",
    "alan":    "en_GB-alan-medium",
}


def _ensure_piper_voice(voice: str) -> tuple[Path, Path]:
    """Download a Piper voice model + config if not already present. Returns (model.onnx, model.json)."""
    import urllib.request
    stem = PIPER_VOICES.get(voice, voice)
    PIPER_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    onnx_path = PIPER_MODEL_DIR / f"{stem}.onnx"
    json_path = PIPER_MODEL_DIR / f"{stem}.onnx.json"
    if not onnx_path.exists() or not json_path.exists():
        # HuggingFace URL layout: rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx
        parts = stem.split("-")
        if len(parts) < 3:
            raise RuntimeError(f"piper voice id {stem!r} not understood")
        lang_full = parts[0]                          # en_US
        lang_top = lang_full.split("_")[0]            # en
        voice_name = parts[1]                         # amy
        quality = parts[2]                            # medium
        base = (f"https://huggingface.co/rhasspy/piper-voices/resolve/main/"
                f"{lang_top}/{lang_full}/{voice_name}/{quality}/{stem}")
        print(f"[tts] downloading piper voice {stem}…", file=sys.stderr)
        urllib.request.urlretrieve(f"{base}.onnx", onnx_path)
        urllib.request.urlretrieve(f"{base}.onnx.json", json_path)
    return onnx_path, json_path


def _piper_say(text: str, voice: str, out: Path) -> Path:
    """Synthesize with Piper. Requires `piper-tts` (uv pip install '.[tts-local]')."""
    try:
        from piper import PiperVoice  # type: ignore
    except Exception as e:
        raise RuntimeError(
            f"piper-tts not installed: {e}. Run: uv pip install 'piper-tts'"
        )
    import wave

    onnx, _cfg = _ensure_piper_voice(voice)
    piper_voice = PiperVoice.load(str(onnx))
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(piper_voice.config.sample_rate)
        for chunk in piper_voice.synthesize(text):
            # New piper API yields AudioChunk; older yields bytes
            data = getattr(chunk, "audio_int16_bytes", None) or chunk
            wf.writeframes(data)
    return out


def _kokoro_say(text: str, voice: str, out: Path) -> Path:
    """Synthesize with Kokoro-82M (free, ~ElevenLabs quality).

    Requires the kokoro-onnx model files. On first call this downloads:
        kokoro-v0_19.onnx       (~330 MB)
        voices.bin              (~5 MB)
    to ~/.video-studio/kokoro-models/, then synthesizes.
    """
    try:
        from kokoro_onnx import Kokoro  # type: ignore
    except Exception as e:
        raise RuntimeError(
            f"kokoro-onnx not installed: {e}. Run: uv pip install kokoro-onnx soundfile"
        )
    import urllib.request
    import soundfile as sf  # type: ignore

    base_dir = Path.home() / ".video-studio" / "kokoro-models"
    base_dir.mkdir(parents=True, exist_ok=True)
    model_path = base_dir / "kokoro-v0_19.onnx"
    voices_path = base_dir / "voices.bin"
    if not model_path.exists():
        print("[tts] downloading kokoro model…", file=sys.stderr)
        urllib.request.urlretrieve(
            "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files/kokoro-v0_19.onnx",
            model_path,
        )
    if not voices_path.exists():
        print("[tts] downloading kokoro voices…", file=sys.stderr)
        urllib.request.urlretrieve(
            "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files/voices.bin",
            voices_path,
        )

    kokoro = Kokoro(str(model_path), str(voices_path))
    # Kokoro voice IDs use the af_/am_/bf_/bm_ prefix; map our friendly aliases.
    voice_id = {"nova": "af_bella", "onyx": "am_michael", "alloy": "af_sarah",
                "fable": "bf_emma", "echo": "bm_george", "shimmer": "af_nicole"}.get(voice, voice)
    samples, sample_rate = kokoro.create(text, voice=voice_id, speed=1.0, lang="en-us")
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), samples, sample_rate)
    return out


def _xtts_say(text: str, voice: str, reference_audio: Path | None, out: Path) -> Path:
    """Synthesize with Coqui XTTS-v2 voice cloning.

    Requires reference_audio (~30s of clear speech) for voice cloning. Coqui TTS pulls
    a heavy model on first run; runs on CPU or GPU.
    """
    try:
        from TTS.api import TTS  # type: ignore
    except Exception as e:
        raise RuntimeError(
            f"Coqui TTS not installed: {e}. Run: uv pip install '.[tts-clone]'"
        )
    if not reference_audio or not reference_audio.exists():
        raise RuntimeError("XTTS requires --reference-audio (30s wav for voice cloning)")
    tts = TTS(model_name="tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False, gpu=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    tts.tts_to_file(text=text, speaker_wav=str(reference_audio), language="en", file_path=str(out))
    return out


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
                elif resolved == "xtts":
                    _xtts_say(b["text"], voice, reference_audio, p)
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
