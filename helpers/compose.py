"""EDL → ffmpeg build.sh emitter.

Reads a validated EDL JSON and emits a self-contained build.sh that produces
``edit/final.mp4``. Honors format-profile defaults (crop-to-fill, LUFS targets,
sidechain ducking, fades, caption burn) and the optional extras:

    - Smart zoom ramps via zoompan (per-segment ``zoom_ramp`` block)
    - Cross-fade between segments (``cut_style: xfade``)
    - Annotation overlays (highlights, arrows, badges, labels) from EDL.annotations[]
    - Animation overlays (from helpers/animation/) via EDL.overlays[]
    - Cursor smoothing — bezier-path simulated cursor overlay

Usage:
    uv run python helpers/compose.py build work/edl.json [--out build.sh]
    bash build.sh
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from helpers.grade import PRESETS as GRADE_PRESETS


FFMPEG_DEFAULT = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"


def _escape_filter(s: str) -> str:
    """Escape a path/string for use inside an ffmpeg filter expression."""
    return s.replace("\\", "\\\\").replace(":", "\\:").replace(",", "\\,").replace("'", "\\'")


def _segment_filter(seg: dict, input_idx: int, label: str, target_w: int, target_h: int) -> str:
    H = int(seg.get("scale_height") or target_h)
    crop_w, crop_h = seg.get("crop", [target_w, target_h])
    grade_chain = GRADE_PRESETS.get(seg.get("grade", "neutral_punch"), "")
    grade_part = f",{grade_chain}" if grade_chain else ""

    # Speed: <1.0 = slow-mo, >1.0 = speed-up. Applied as setpts=PTS/speed after trim.
    # Audio speed must be matched separately via atempo (handled in the audio chain).
    speed = float(seg.get("speed", 1.0))
    speed_part = f",setpts=PTS/{speed}" if speed != 1.0 else ""

    # Zoom ramp: zoom_from → zoom_to over the segment duration, anchored on a point in
    # the scaled-source frame. Uses zoompan. If only static `zoom` (or `scale_height`) is
    # given, skip ramp.
    #
    # Anchor coordinates (anchor_x, anchor_y) are normalized [0, 1] over the scaled-source
    # frame (0.5, 0.5 = center). This is portable across aspect ratios — you don't have to
    # know the scaled-source dimensions. Pixel coordinates (center_x, center_y) are
    # accepted for back-compat but normalized anchors are recommended.
    ramp = seg.get("zoom_ramp")
    if ramp and ramp.get("zoom_to", 1.0) != ramp.get("zoom_from", 1.0):
        seg_dur = seg["src_out"] - seg["src_in"]
        z0 = ramp.get("zoom_from", 1.0)
        z1 = ramp.get("zoom_to", 1.2)
        ax = ramp.get("anchor_x")
        ay = ramp.get("anchor_y")
        if ax is None and "center_x" in ramp:
            # Back-compat path: treat as fraction of crop_w
            ax = float(ramp["center_x"]) / crop_w
        if ay is None and "center_y" in ramp:
            ay = float(ramp["center_y"]) / crop_h
        ax = 0.5 if ax is None else float(ax)
        ay = 0.5 if ay is None else float(ay)
        fps = ramp.get("fps", 30)
        total_frames = max(1, int(seg_dur * fps))
        # zoompan needs unique-per-frame z expression; ramp linearly
        zoom_expr = f"if(lte(on,{total_frames}),{z0}+({z1}-{z0})*on/{total_frames},{z1})"
        # Anchor-based x/y: keep the (ax,ay) point of the scaled source fixed in the
        # output as the zoom progresses. At zoom z, we sample (iw/z) × (ih/z) starting at
        # (ax*iw - (iw/z)*ax, ay*ih - (ih/z)*ay) = (ax*iw*(1-1/z), ay*ih*(1-1/z)).
        x_expr = f"iw*{ax}*(1-1/zoom)"
        y_expr = f"ih*{ay}*(1-1/zoom)"
        # Build with zoompan after scaling base; output sized crop_w × crop_h
        return (
            f"[{input_idx}:v]trim={seg['src_in']}:{seg['src_out']},setpts=PTS-STARTPTS{speed_part},"
            f"scale=-2:{H}:flags=lanczos,setsar=1,"
            f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d=1:fps={fps}:s={crop_w}x{crop_h},"
            f"setsar=1{grade_part},format=yuv420p[{label}];"
        )

    return (
        f"[{input_idx}:v]trim={seg['src_in']}:{seg['src_out']},setpts=PTS-STARTPTS{speed_part},"
        f"scale=-2:{H}:flags=lanczos,crop={crop_w}:{crop_h},setsar=1{grade_part},"
        f"format=yuv420p[{label}];"
    )


def _xfade_concat(seg_labels: list[str], seg_durs: list[float], xfade_dur: float, out_label: str) -> list[str]:
    """Chain segments with xfade transitions. Returns filter snippets."""
    if len(seg_labels) == 1:
        return [f"[{seg_labels[0]}]copy[{out_label}];"]
    parts: list[str] = []
    cur_label = seg_labels[0]
    cur_dur = seg_durs[0]
    for i in range(1, len(seg_labels)):
        nxt = seg_labels[i]
        out = f"{out_label}_x{i}"
        offset = cur_dur - xfade_dur
        parts.append(
            f"[{cur_label}][{nxt}]xfade=transition=fade:duration={xfade_dur}:offset={offset:.3f}[{out}];"
        )
        cur_label = out
        cur_dur = cur_dur + seg_durs[i] - xfade_dur
    parts.append(f"[{cur_label}]copy[{out_label}];")
    return parts


def _overlay_filter(stream_in: str, overlay_path: str, t0: float, t1: float,
                    x: int | str, y: int | str, stream_out: str, fade_ms: int = 0) -> tuple[str, int]:
    """Generate a movie overlay snippet. Returns (snippet, n_inputs_used) — always 0 since we use 'movie='.

    The overlay's internal time is shifted so its frame 0 aligns with t0 on the main
    timeline. Without this shift, the overlay's `movie=` source plays from t=0 of the
    filter chain — by the time `enable=between(t0,t1)` kicks in, a short overlay clip
    may have already finished playing.
    """
    esc = _escape_filter(overlay_path)
    enable = f"between(t,{t0},{t1})"
    tag = int(t0 * 1000)
    if fade_ms:
        return (
            f"movie='{esc}',setpts=PTS-STARTPTS+{t0}/TB[ov_src_{tag}];"
            f"[ov_src_{tag}]format=rgba,fade=t=in:st={t0}:d={fade_ms/1000}:alpha=1,"
            f"fade=t=out:st={t1 - fade_ms/1000:.3f}:d={fade_ms/1000}:alpha=1[ov_{tag}];"
            f"[{stream_in}][ov_{tag}]overlay=x={x}:y={y}:enable='{enable}':format=auto[{stream_out}];",
            0,
        )
    return (
        f"movie='{esc}',setpts=PTS-STARTPTS+{t0}/TB[ov_src_{tag}];"
        f"[{stream_in}][ov_src_{tag}]overlay=x={x}:y={y}:enable='{enable}':format=auto[{stream_out}];",
        0,
    )


def _bezier_cursor_overlay(stream_in: str, cursor_png: str, t0: float, t1: float,
                            x0: int, y0: int, x1: int, y1: int, stream_out: str) -> str:
    """Animate cursor along a bezier path from (x0,y0) to (x1,y1) over [t0,t1].

    Uses ffmpeg overlay with time-based x/y expressions. Simple quadratic ease-in-out
    via half-cosine; bezier would need precomputed sendcmd which is fragile, so we use
    a closed-form expression that's smooth and stable.
    """
    esc = _escape_filter(cursor_png)
    dur = max(0.05, t1 - t0)
    # Normalized progress p ∈ [0,1] then ease-in-out: 0.5 - 0.5*cos(pi*p)
    # Expression must reference ffmpeg `t` (presentation time in seconds)
    p_expr = f"clip((t-{t0})/{dur},0,1)"
    ease = f"(0.5-0.5*cos(PI*{p_expr}))"
    x_expr = f"{x0}+({x1}-{x0})*{ease}"
    y_expr = f"{y0}+({y1}-{y0})*{ease}"
    enable = f"between(t,{t0},{t1})"
    return (
        f"movie='{esc}'[cursor_{int(t0*1000)}];"
        f"[{stream_in}][cursor_{int(t0*1000)}]overlay=x='{x_expr}':y='{y_expr}':"
        f"enable='{enable}':format=auto[{stream_out}];"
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
    cut_style = edl.get("cut_style", "hard")  # "hard" | "xfade"
    xfade_dur = float(edl.get("xfade_duration", 0.4))

    # Build input list with stable indices: voice first, screens, music last
    input_names = list(inputs.keys())
    if "voice" in input_names:
        input_names.remove("voice"); input_names = ["voice"] + input_names
    if "music" in input_names:
        input_names.remove("music"); input_names = input_names + ["music"]
    input_paths = [inputs[n] for n in input_names]
    idx_of = {n: i for i, n in enumerate(input_names)}

    filters: list[str] = []
    track_labels: list[str] = []

    tracks = edl["video_tracks"]
    panel_h = play_h // len(tracks) if len(tracks) > 1 else play_h

    for ti, track in enumerate(tracks):
        target_h = panel_h
        target_w = play_w
        seg_labels: list[str] = []
        seg_durs: list[float] = []
        for si, seg in enumerate(track["segments"]):
            label = f"t{ti}_s{si}"
            filters.append(_segment_filter(seg, idx_of[seg["input"]], label, target_w, target_h))
            seg_labels.append(label)
            seg_durs.append(seg["src_out"] - seg["src_in"])

        track_label = f"track{ti}"
        if cut_style == "xfade":
            filters.extend(_xfade_concat(seg_labels, seg_durs, xfade_dur, track_label))
        else:
            filters.append(
                "".join(f"[{l}]" for l in seg_labels)
                + f"concat=n={len(seg_labels)}:v=1:a=0[{track_label}];"
            )
        track_labels.append(track_label)

    # Stack or pass-through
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

    # Annotations + animation overlays + cursor smoothing — applied as overlay tracks
    cur_stream = "stacked_fade"
    overlay_idx = 0

    # Annotations from EDL.annotations[] — each entry has {asset: <png>, t0, t1, x, y, fade_ms?}
    for ann in (edl.get("annotations") or []):
        if not ann.get("asset"):
            continue
        nxt = f"annot_{overlay_idx}"
        snippet, _ = _overlay_filter(
            cur_stream, ann["asset"], ann["t0"], ann["t1"],
            ann.get("x", 0), ann.get("y", 0), nxt, ann.get("fade_ms", 200),
        )
        filters.append(snippet)
        cur_stream = nxt
        overlay_idx += 1

    # Animation overlays from EDL.overlays[] — entries have {asset: <mov>, t0, t1, x, y}
    for ov in (edl.get("overlays") or []):
        if not ov.get("asset"):
            continue
        nxt = f"anim_{overlay_idx}"
        snippet, _ = _overlay_filter(
            cur_stream, ov["asset"], ov["t0"], ov["t1"],
            ov.get("x", 0), ov.get("y", 0), nxt, ov.get("fade_ms", 0),
        )
        filters.append(snippet)
        cur_stream = nxt
        overlay_idx += 1

    # Cursor smoothing: EDL.cursor_paths[] = [{cursor_png, t0, t1, x0, y0, x1, y1}, ...]
    for cp in (edl.get("cursor_paths") or []):
        nxt = f"cur_{overlay_idx}"
        filters.append(_bezier_cursor_overlay(
            cur_stream, cp["cursor_png"], cp["t0"], cp["t1"],
            cp["x0"], cp["y0"], cp["x1"], cp["y1"], nxt,
        ))
        cur_stream = nxt
        overlay_idx += 1

    # Caption burn (LAST so it always sits on top)
    captions_spec = edl.get("captions") or {}
    ass_path: Path | None = None
    if captions_spec.get("from_srt"):
        if captions_spec.get("ass_path"):
            ass_path = Path(captions_spec["ass_path"])
        else:
            srt = Path(captions_spec["from_srt"])
            ass_path = srt.parent / "captions.ass"

    if ass_path:
        ass_str = str(ass_path).replace(":", "\\:").replace(",", "\\,")
        filters.append(f"[{cur_stream}]ass={ass_str}[vout];")
    else:
        filters.append(f"[{cur_stream}]copy[vout];")

    # Audio chain
    voice_idx = idx_of[audio["voice_input"]]
    voice_loud = audio.get("voice_loudnorm_I", -14)

    # Match audio speed to video speed if all voice-input segments share one speed.
    voice_speeds = [
        float(s.get("speed", 1.0))
        for track in tracks for s in track["segments"]
        if s["input"] == audio["voice_input"]
    ]
    audio_speed = voice_speeds[0] if voice_speeds and len(set(voice_speeds)) == 1 else 1.0
    speed_audio_part = ""
    if audio_speed != 1.0:
        # atempo per-call range is [0.5, 2.0]; chain multiple calls for outside that range.
        s = audio_speed
        atempo_chain: list[str] = []
        while s < 0.5:
            atempo_chain.append("atempo=0.5"); s /= 0.5
        while s > 2.0:
            atempo_chain.append("atempo=2.0"); s /= 2.0
        atempo_chain.append(f"atempo={s}")
        speed_audio_part = "," + ",".join(atempo_chain)

    audio_parts: list[str] = []
    if audio.get("music_input"):
        music_idx = idx_of[audio["music_input"]]
        music_loud = audio.get("music_loudnorm_I", -26)
        music_start = audio.get("music_start", 0)
        sc = audio.get("sidechain", {"threshold": 0.04, "ratio": 10, "attack": 10, "release": 400})
        audio_parts.append(
            f"[{voice_idx}:a]highpass=f=80{speed_audio_part},loudnorm=I={voice_loud}:LRA=11:TP=-1.5[voice];"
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
            f"[{voice_idx}:a]highpass=f=80{speed_audio_part},loudnorm=I={voice_loud}:LRA=11:TP=-1.5,"
            f"afade=t=in:st=0:d={audio.get('fade_in', 0.3)},"
            f"afade=t=out:st={fade_out_start}:d={audio.get('fade_out', 1.0)}[aout]"
        )

    filter_complex = "".join(filters) + "".join(audio_parts)

    lines: list[str] = []
    lines.append("#!/usr/bin/env bash")
    lines.append("set -euo pipefail")
    lines.append('cd "$(dirname "$0")"')
    lines.append("")
    lines.append(f"FFMPEG={FFMPEG_DEFAULT}")
    lines.append('[[ -x "$FFMPEG" ]] || FFMPEG=$(command -v ffmpeg)')
    lines.append("")
    lines.append("mkdir -p edit")
    lines.append("")
    lines.append('"$FFMPEG" -y \\')
    for p in input_paths:
        if p == inputs.get("music"):
            lines.append(f'  -stream_loop -1 -i "{p}" \\')
        else:
            lines.append(f'  -i "{p}" \\')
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
