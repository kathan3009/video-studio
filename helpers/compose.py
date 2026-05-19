"""EDL → ffmpeg build.sh emitter.

Reads a validated EDL JSON and emits a self-contained build.sh in the working dir that
ffmpeg can run to produce ``edit/final.mp4``. Honors format-profile defaults
(crop-to-fill, LUFS targets, sidechain ducking, 30ms cut fades, caption burn).

Usage:
    uv run python helpers/compose.py build work/edl.json [--out build.sh]
    bash build.sh
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from helpers.grade import PRESETS as GRADE_PRESETS


FFMPEG_DEFAULT = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"


def _segment_filter(seg: dict, input_idx: int, label: str, target_w: int, target_h: int) -> str:
    """Build filter snippet for a single video segment with crop-to-fill + grade.

    Pattern:
        [N:v]trim=src_in:src_out,setpts=PTS-STARTPTS,scale=-2:H:flags=lanczos,
             crop=W:H,setsar=1,<grade>,format=yuv420p[label];
    """
    H = int(seg.get("scale_height") or target_h)
    crop_w, crop_h = seg.get("crop", [target_w, target_h])
    grade_chain = GRADE_PRESETS.get(seg.get("grade", "neutral_punch"), "")
    grade_part = f",{grade_chain}" if grade_chain else ""
    return (
        f"[{input_idx}:v]trim={seg['src_in']}:{seg['src_out']},setpts=PTS-STARTPTS,"
        f"scale=-2:{H}:flags=lanczos,crop={crop_w}:{crop_h},setsar=1{grade_part},"
        f"format=yuv420p[{label}];"
    )


def build(edl_path: Path, out: Path | None = None) -> Path:
    edl = json.loads(edl_path.read_text())
    cwd = edl_path.parent.parent.resolve()
    out = out or (cwd / "build.sh")

    play_w, play_h = edl.get("play_res", [1080, 1920])
    duration = float(edl["duration"])
    inputs = edl["inputs"]
    audio = edl["audio"]
    fade = edl.get("video_fade", {"in": 0.3, "out": 1.0})

    # Build input list with stable indices: voice first, screens, music last
    input_names = list(inputs.keys())
    # Force voice first (idx 0), music last (last idx)
    if "voice" in input_names:
        input_names.remove("voice")
        input_names = ["voice"] + input_names
    if "music" in input_names:
        input_names.remove("music")
        input_names = input_names + ["music"]
    input_paths = [inputs[n] for n in input_names]
    idx_of = {n: i for i, n in enumerate(input_names)}

    # Video filter graph
    filters: list[str] = []
    track_labels: list[str] = []

    tracks = edl["video_tracks"]
    panel_h = play_h // len(tracks) if len(tracks) > 1 else play_h

    for ti, track in enumerate(tracks):
        target_h = panel_h
        target_w = play_w
        seg_labels: list[str] = []
        for si, seg in enumerate(track["segments"]):
            label = f"t{ti}_s{si}"
            seg_filter = _segment_filter(seg, idx_of[seg["input"]], label, target_w, target_h)
            filters.append(seg_filter)
            seg_labels.append(label)
        # concat segments → panel track
        track_label = f"track{ti}"
        filters.append(
            "".join(f"[{l}]" for l in seg_labels)
            + f"concat=n={len(seg_labels)}:v=1:a=0[{track_label}];"
        )
        track_labels.append(track_label)

    # Stack or pass-through depending on track count
    if len(track_labels) == 1:
        filters.append(f"[{track_labels[0]}]copy[stacked];")
    else:
        filters.append(
            "".join(f"[{l}]" for l in track_labels) + f"vstack=inputs={len(track_labels)}[stacked];"
        )

    # Video fades
    fade_out_start = duration - fade["out"]
    filters.append(
        f"[stacked]fade=t=in:st=0:d={fade['in']},"
        f"fade=t=out:st={fade_out_start}:d={fade['out']}[stacked_fade];"
    )

    # Caption burn
    captions_spec = edl.get("captions") or {}
    ass_path: Path | None = None
    if captions_spec.get("from_srt"):
        # caption build is done outside compose; we expect caption_style.py to have
        # written work/captions.ass already (or pass `captions.ass_path` in EDL).
        if captions_spec.get("ass_path"):
            ass_path = Path(captions_spec["ass_path"])
        else:
            # default to work/captions.ass next to the SRT
            srt = Path(captions_spec["from_srt"])
            ass_path = srt.parent / "captions.ass"

    if ass_path:
        # Escape ASS path for ffmpeg filter syntax
        ass_str = str(ass_path).replace(":", "\\:").replace(",", "\\,")
        filters.append(f"[stacked_fade]ass={ass_str}[vout];")
    else:
        filters.append("[stacked_fade]copy[vout];")

    # Audio chain
    voice_idx = idx_of[audio["voice_input"]]
    voice_loud = audio.get("voice_loudnorm_I", -14)
    cut_fade_ms = audio.get("cut_fade_ms", 30)

    audio_parts: list[str] = []
    if audio.get("music_input"):
        music_idx = idx_of[audio["music_input"]]
        music_loud = audio.get("music_loudnorm_I", -26)
        music_start = audio.get("music_start", 0)
        sc = audio.get("sidechain", {"threshold": 0.04, "ratio": 10, "attack": 10, "release": 400})
        audio_parts.append(
            f"[{voice_idx}:a]highpass=f=80,loudnorm=I={voice_loud}:LRA=11:TP=-1.5[voice];"
            f"[voice]asplit=2[voice_sc][voice_mix];"
            f"[{music_idx}:a]atrim=start={music_start}:duration={duration},asetpts=PTS-STARTPTS,"
            f"loudnorm=I={music_loud}:LRA=11:TP=-3[music_norm];"
            f"[music_norm][voice_sc]sidechaincompress=threshold={sc['threshold']}:ratio={sc['ratio']}"
            f":attack={sc['attack']}:release={sc['release']}:level_sc=1[music_ducked];"
            f"[voice_mix][music_ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[amix];"
            f"[amix]afade=t=in:st=0:d={audio.get('fade_in', 0.3)},"
            f"afade=t=out:st={fade_out_start}:d={audio.get('fade_out', 1.0)}[aout]"
        )
    else:
        audio_parts.append(
            f"[{voice_idx}:a]highpass=f=80,loudnorm=I={voice_loud}:LRA=11:TP=-1.5,"
            f"afade=t=in:st=0:d={audio.get('fade_in', 0.3)},"
            f"afade=t=out:st={fade_out_start}:d={audio.get('fade_out', 1.0)}[aout]"
        )

    filter_complex = "".join(filters) + "".join(audio_parts)

    # Build the bash script
    lines: list[str] = []
    lines.append("#!/usr/bin/env bash")
    lines.append("set -euo pipefail")
    lines.append(f'cd "$(dirname "$0")"')
    lines.append("")
    lines.append(f"FFMPEG={FFMPEG_DEFAULT}")
    lines.append('[[ -x "$FFMPEG" ]] || FFMPEG=$(command -v ffmpeg)')
    lines.append("")
    lines.append("mkdir -p edit")
    lines.append("")
    lines.append('"$FFMPEG" -y \\')
    for p in input_paths:
        # Music: stream_loop -1 so it plays for the full duration
        if p == inputs.get("music"):
            lines.append(f'  -stream_loop -1 -i "{p}" \\')
        else:
            lines.append(f'  -i "{p}" \\')
    # Write filter_complex via -filter_complex_script to avoid newline/whitespace issues
    lines.append(f'  -filter_complex "{filter_complex}" \\')
    lines.append('  -map "[vout]" -map "[aout]" \\')
    lines.append("  -c:v libx264 -preset medium -crf 19 -pix_fmt yuv420p -profile:v high -level 4.2 \\")
    lines.append("  -r 30 -g 60 \\")
    lines.append("  -c:a aac -b:a 192k -ar 44100 -ac 2 \\")
    lines.append("  -movflags +faststart \\")
    lines.append("  -shortest \\")
    lines.append("  edit/final.mp4")
    lines.append("")
    lines.append('echo "wrote edit/final.mp4"')

    out.write_text("\n".join(lines))
    out.chmod(0o755)
    print(f"[compose] wrote {out}", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("edl", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    build(args.edl, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
