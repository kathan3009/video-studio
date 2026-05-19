"""Format-aware caption styling — emits an ASS file from a refined SRT.

Supersedes a plain srt_to_ass.py call by adding per-format style presets, optional
karaoke word-highlight (read from .words.json), pop-in transitions, and speaker color.

Usage:
    uv run python helpers/caption_style.py build <refined.srt>
        --profile reel_pop_3word [--out work/captions.ass]
        [--words work/source.words.json]        # required for karaoke
        [--speakers S0=#ffd60a,S1=#00c2ff]      # podcast-only override
        [--play-res 1080:1920]                  # target frame for the burn (W:H)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from helpers.refine_srt import parse as parse_srt


# Profile spec: keys interpreted by build()
PROFILES: dict[str, dict] = {
    "reel_pop_3word": {
        "fontname": "Helvetica", "bold": 1, "fontsize": 64,
        "primary": "&H00FFFFFF", "outline_color": "&H64000000",
        "outline": 2, "shadow": 2, "alignment": 5,
        "margin_l": 120, "margin_r": 120, "margin_v": 0,
        "chunk_size": 3, "case": "upper",
    },
    "podcast_2word_pop": {
        "fontname": "Helvetica", "bold": 1, "fontsize": 72,
        "primary": "&H00FFFFFF", "outline_color": "&HFF000000",
        "outline": 2, "shadow": 1, "alignment": 2,
        "margin_l": 120, "margin_r": 120, "margin_v": 220,
        "chunk_size": 2, "case": "upper", "pop_in": True, "speaker_color": True,
    },
    "tutorial_line": {
        "fontname": "Helvetica", "bold": 0, "fontsize": 48,
        "primary": "&H00FFFFFF", "outline_color": "&HFF000000",
        "outline": 2, "shadow": 1, "alignment": 2,
        "margin_l": 120, "margin_r": 120, "margin_v": 60,
        "chunk_size": 0, "case": "sentence",
    },
    "explainer_karaoke": {
        "fontname": "Helvetica", "bold": 1, "fontsize": 56,
        "primary": "&H00FFFFFF", "outline_color": "&HFF000000",
        "outline": 2, "shadow": 1, "alignment": 2,
        "margin_l": 200, "margin_r": 200, "margin_v": 120,
        "chunk_size": 0, "case": "sentence", "karaoke": True,
        "highlight": "&H000AD6FF",
    },
    "square_center": {
        "fontname": "Helvetica", "bold": 1, "fontsize": 60,
        "primary": "&H00FFFFFF", "outline_color": "&HFF000000",
        "outline": 2, "shadow": 2, "alignment": 5,
        "margin_l": 120, "margin_r": 120, "margin_v": 0,
        "chunk_size": 3, "case": "upper",
    },
}


def _fmt_ass_ts(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t - h * 3600 - m * 60
    cs = int(round((s - int(s)) * 100))
    s = int(s)
    if cs == 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _apply_case(text: str, case: str) -> str:
    if case == "upper":
        return text.upper()
    if case == "sentence":
        return text[:1].upper() + text[1:] if text else text
    return text


def _chunk(text: str, n: int) -> list[str]:
    words = text.split()
    if n <= 0 or len(words) <= n:
        return [" ".join(words)]
    return [" ".join(words[i:i + n]) for i in range(0, len(words), n)]


def _events(srt_path: Path, profile: dict, words_json: Path | None) -> list[tuple[float, float, str]]:
    cues = parse_srt(srt_path.read_text())
    case = profile.get("case", "sentence")
    chunk_size = profile.get("chunk_size", 0)
    karaoke = profile.get("karaoke", False)
    pop_in = profile.get("pop_in", False)

    events: list[tuple[float, float, str]] = []

    if karaoke and words_json and words_json.exists():
        import json
        words = json.loads(words_json.read_text())
        # Group words per cue, render with \k tags
        for c in cues:
            cue_words = [w for w in words if w["start"] >= c.t0 - 0.05 and w["end"] <= c.t1 + 0.05]
            if not cue_words:
                events.append((c.t0, c.t1, _apply_case(c.text, case)))
                continue
            parts: list[str] = []
            for w in cue_words:
                dur_cs = max(1, int(round((w["end"] - w["start"]) * 100)))
                txt = _apply_case(w["word"], case).replace("{", "\\{").replace("}", "\\}")
                parts.append(f"{{\\K{dur_cs}}}{txt}")
            events.append((c.t0, c.t1, " ".join(parts)))
        return events

    # Plain chunked rendering
    for c in cues:
        groups = _chunk(c.text, chunk_size)
        total = sum(max(1, len(g.split())) for g in groups)
        cur = c.t0
        for g in groups:
            share = max(1, len(g.split())) / total
            end = cur + (c.t1 - c.t0) * share
            text = _apply_case(g, case)
            if pop_in:
                text = "{\\t(0,80,\\fscx105\\fscy105)}" + text
            events.append((cur, end, text))
            cur = end
    return events


def build(
    srt_path: Path,
    profile_name: str,
    out: Path,
    words_json: Path | None = None,
    speakers: dict[str, str] | None = None,
    play_res: tuple[int, int] = (1080, 1920),
) -> Path:
    profile = PROFILES[profile_name].copy()
    events = _events(srt_path, profile, words_json)

    style_name = "Pop"
    style = (
        f"Style: {style_name},{profile['fontname']},{profile['fontsize']},"
        f"{profile['primary']},{profile['primary']},{profile['outline_color']},"
        f"&H40000000,{profile['bold']},0,0,0,100,100,0,0,1,"
        f"{profile['outline']},{profile['shadow']},{profile['alignment']},"
        f"{profile['margin_l']},{profile['margin_r']},{profile['margin_v']},1"
    )

    out_lines: list[str] = []
    out_lines += [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {play_res[0]}",
        f"PlayResY: {play_res[1]}",
        "ScaledBorderAndShadow: yes",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        style,
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for s, e, text in events:
        if e <= s:
            e = s + 0.2
        out_lines.append(f"Dialogue: 0,{_fmt_ass_ts(s)},{_fmt_ass_ts(e)},{style_name},,0,0,0,,{text}")

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(out_lines) + "\n")
    print(f"[caption_style] wrote {out} ({len(events)} events, profile={profile_name})", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("srt", type=Path)
    ap.add_argument("--profile", required=True, choices=list(PROFILES))
    ap.add_argument("--out", type=Path, default=Path("work/captions.ass"))
    ap.add_argument("--words", type=Path, default=None)
    ap.add_argument("--speakers", default=None)
    ap.add_argument("--play-res", default="1080:1920")
    args = ap.parse_args()
    speakers = dict(kv.split("=", 1) for kv in args.speakers.split(",")) if args.speakers else None
    w, h = (int(x) for x in args.play_res.split(":"))
    build(args.srt, args.profile, args.out, args.words, speakers, (w, h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
