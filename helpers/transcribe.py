"""Transcribe audio/video to word-level SRT using faster-whisper.

Free, local, no paid API. Outputs an SRT alongside the source, plus a `.words.json` with
per-word timestamps used downstream by `pack_takes.py` and the EDL planner.

Usage:
    uv run python helpers/transcribe.py <input> [--model large-v3] [--lang en] [--out-dir DIR]

Output files (in out_dir, default work/):
    <stem>.srt              # word-level cues
    <stem>.words.json       # [{start, end, word, prob}, ...]
    <stem>.transcript.txt   # plain-text transcript
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _fmt_srt_ts(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        s += 1
        ms = 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def transcribe(
    src: Path,
    out_dir: Path,
    model: str = "large-v3",
    lang: str | None = None,
    compute_type: str = "auto",
) -> dict:
    """Run faster-whisper on ``src``. Returns paths dict."""
    from faster_whisper import WhisperModel

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src.stem

    # auto compute_type: prefer int8 on CPU for speed; float16 if CUDA available
    if compute_type == "auto":
        try:
            import torch  # type: ignore
            compute_type = "float16" if torch.cuda.is_available() else "int8"
        except Exception:
            compute_type = "int8"

    device = "cpu"
    try:
        import torch  # type: ignore
        if torch.cuda.is_available():
            device = "cuda"
    except Exception:
        pass

    print(f"[transcribe] loading {model} on {device} ({compute_type})", file=sys.stderr)
    wm = WhisperModel(model, device=device, compute_type=compute_type)

    print(f"[transcribe] transcribing {src.name}", file=sys.stderr)
    segments, info = wm.transcribe(
        str(src),
        language=lang,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
    )

    words: list[dict] = []
    srt_lines: list[str] = []
    plain: list[str] = []
    cue_idx = 0
    for seg in segments:
        cue_idx += 1
        srt_lines.append(str(cue_idx))
        srt_lines.append(f"{_fmt_srt_ts(seg.start)} --> {_fmt_srt_ts(seg.end)}")
        srt_lines.append(seg.text.strip())
        srt_lines.append("")
        plain.append(seg.text.strip())
        if seg.words:
            for w in seg.words:
                words.append(
                    {
                        "start": float(w.start),
                        "end": float(w.end),
                        "word": w.word.strip(),
                        "prob": float(getattr(w, "probability", 0.0) or 0.0),
                    }
                )

    srt_path = out_dir / f"{stem}.srt"
    words_path = out_dir / f"{stem}.words.json"
    txt_path = out_dir / f"{stem}.transcript.txt"
    srt_path.write_text("\n".join(srt_lines) + "\n")
    words_path.write_text(json.dumps(words, indent=2))
    txt_path.write_text(" ".join(plain) + "\n")

    print(
        f"[transcribe] wrote {srt_path.name} ({cue_idx} cues, {len(words)} words)",
        file=sys.stderr,
    )

    return {
        "srt_path": str(srt_path),
        "words_json_path": str(words_path),
        "transcript_txt_path": str(txt_path),
        "language": info.language,
        "language_probability": info.language_probability,
        "duration": info.duration,
        "cues": cue_idx,
        "words": len(words),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("work"))
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--lang", default=None)
    ap.add_argument("--compute-type", default="auto")
    args = ap.parse_args()

    result = transcribe(args.input, args.out_dir, args.model, args.lang, args.compute_type)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
