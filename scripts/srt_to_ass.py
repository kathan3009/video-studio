#!/usr/bin/env python3
"""Convert a (refined) SRT to a styled ASS for burning into a 1080x1920 reel.

Reflows into short word-chunks for TikTok/Reels "pop" caption style. Pre-refine the SRT
with the AI cleanup step in SKILL.md (fix proper nouns and domains) *before* running this.

Usage: srt_to_ass.py <input.srt> <output.ass> [chunk_size=3] [fontsize=64]
"""
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1])
DST = Path(sys.argv[2])
CHUNK_SIZE = int(sys.argv[3]) if len(sys.argv) > 3 else 3
FONTSIZE = int(sys.argv[4]) if len(sys.argv) > 4 else 64

TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def to_sec(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def fmt(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t - h * 3600 - m * 60
    cs = int(round((s - int(s)) * 100))
    s = int(s)
    if cs == 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def parse_srt(text):
    cues = []
    block = []
    for line in text.splitlines():
        if not line.strip():
            if block:
                cues.append(block)
                block = []
            continue
        block.append(line)
    if block:
        cues.append(block)
    out = []
    for c in cues:
        ts_line = next((l for l in c if TS.search(l)), None)
        if not ts_line:
            continue
        m = TS.search(ts_line)
        t0 = to_sec(*m.group(1, 2, 3, 4))
        t1 = to_sec(*m.group(5, 6, 7, 8))
        text = " ".join(l for l in c if not TS.search(l) and not l.strip().isdigit()).strip()
        if text:
            out.append((t0, t1, text))
    return out


def chunk(cues, n):
    events = []
    for t0, t1, text in cues:
        words = text.split()
        groups = [words[i:i + n] for i in range(0, len(words), n)]
        total = len(words)
        cur = t0
        for g in groups:
            share = len(g) / total
            end = cur + (t1 - t0) * share
            events.append((cur, end, " ".join(g).upper()))
            cur = end
    return events


def build_ass(events, fontsize):
    out = []
    out.append("[Script Info]")
    out.append("ScriptType: v4.00+")
    out.append("PlayResX: 1080")
    out.append("PlayResY: 1920")
    out.append("ScaledBorderAndShadow: yes")
    out.append("WrapStyle: 2")
    out.append("")
    out.append("[V4+ Styles]")
    out.append("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding")
    # Alignment=5 = middle-center (sits on the panel seam). White fill, thin black outline, soft shadow.
    out.append(f"Style: Pop,Helvetica,{fontsize},&H00FFFFFF,&H00FFFFFF,&H64000000,&H40000000,1,0,0,0,100,100,0,0,1,2,2,5,120,120,0,1")
    out.append("")
    out.append("[Events]")
    out.append("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text")
    for s, e, t in events:
        if e <= s:
            e = s + 0.2
        out.append(f"Dialogue: 0,{fmt(s)},{fmt(e)},Pop,,0,0,0,,{t}")
    return "\n".join(out)


def main():
    cues = parse_srt(SRC.read_text())
    events = chunk(cues, CHUNK_SIZE)
    DST.write_text(build_ass(events, FONTSIZE))
    print(f"wrote {DST}: {len(events)} events from {len(cues)} cues "
          f"(chunk_size={CHUNK_SIZE}, fontsize={FONTSIZE})")


if __name__ == "__main__":
    main()
