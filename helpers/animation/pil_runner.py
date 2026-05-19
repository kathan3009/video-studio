"""Render simple PIL-based animation overlays.

Spec format (passed as JSON):

    {
      "id": "ov1",
      "duration": 3.0,
      "fps": 30,
      "size": [1080, 200],            # output canvas
      "kind": "text",                  # text | logo | counter | progress | lower_third
      "text": "KEY METRIC: 99.9%",
      "font": "Helvetica",
      "fontsize": 96,
      "color": "#ffffff",
      "stroke_color": "#000000",
      "stroke_width": 2,
      "anim": "fade_in",               # fade_in | slide_up | scale_pop | type_on | counter
      "anim_duration": 0.6,
      "background": "transparent"      # or hex like "#000000aa"
    }

Output: transparent ProRes 4444 .mov in work/overlays/<id>.mov (alpha-channel preserved).

Usage:
    uv run python helpers/animation/pil_runner.py spec.json [--out-dir work/overlays]
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
if not Path(FFMPEG).exists():
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def _font(name: str, size: int):
    candidates = [
        f"/System/Library/Fonts/Supplemental/{name}.ttf",
        f"/System/Library/Fonts/{name}.ttc",
        f"/Library/Fonts/{name}.ttf",
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _hex_to_rgba(s: str | None, default=(255, 255, 255, 255)) -> tuple:
    if not s:
        return default
    s = s.lstrip("#")
    if len(s) == 6:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 255)
    if len(s) == 8:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16))
    return default


def _frame_text(spec: dict, t: float, dur: float) -> Image.Image:
    w, h = spec.get("size", [1080, 200])
    bg = _hex_to_rgba(spec.get("background")) if spec.get("background") and spec["background"] != "transparent" else (0, 0, 0, 0)
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    f = _font(spec.get("font", "Helvetica"), int(spec.get("fontsize", 96)))
    text = spec.get("text", "")
    anim = spec.get("anim", "fade_in")
    anim_dur = float(spec.get("anim_duration", 0.6))
    p = min(1.0, t / anim_dur) if anim_dur > 0 else 1.0
    p_out = 1.0
    out_anim_dur = anim_dur
    if dur - t < out_anim_dur:
        p_out = max(0.0, (dur - t) / out_anim_dur)

    # Compute text bbox and base placement (center)
    bbox = d.textbbox((0, 0), text, font=f, stroke_width=int(spec.get("stroke_width", 0)))
    tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
    cx = w / 2 - tw / 2 - bbox[0]
    cy = h / 2 - th / 2 - bbox[1]

    # Animation transforms
    alpha = 255
    offset_y = 0.0
    scale = 1.0

    if anim == "fade_in":
        alpha = int(255 * p * p_out)
    elif anim == "slide_up":
        offset_y = (1 - p) * h * 0.5
        alpha = int(255 * p * p_out)
    elif anim == "scale_pop":
        scale = 0.4 + 0.6 * p
        alpha = int(255 * p * p_out)
    elif anim == "type_on":
        chars = max(1, int(len(text) * p))
        text = text[:chars]
        alpha = int(255 * p_out)
    elif anim == "counter":
        # text is interpreted as a number target; animate 0 → target
        try:
            target = float(text.replace(",", "").replace("%", ""))
            value = target * p
            text = f"{value:,.0f}" + ("%" if "%" in spec.get("text", "") else "")
        except Exception:
            pass
        alpha = int(255 * p_out)

    fill = _hex_to_rgba(spec.get("color", "#ffffff"))
    fill = (fill[0], fill[1], fill[2], min(255, max(0, alpha)))
    stroke_fill = _hex_to_rgba(spec.get("stroke_color"), default=(0, 0, 0, 200))
    stroke_fill = (stroke_fill[0], stroke_fill[1], stroke_fill[2], min(255, max(0, alpha)))

    if scale != 1.0:
        # Render at base then scale
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((cx, cy + offset_y), text, font=f, fill=fill,
                stroke_width=int(spec.get("stroke_width", 0)), stroke_fill=stroke_fill)
        sw, sh = int(w * scale), int(h * scale)
        scaled = layer.resize((sw, sh), Image.LANCZOS)
        im.paste(scaled, ((w - sw) // 2, (h - sh) // 2), scaled)
    else:
        d.text((cx, cy + offset_y), text, font=f, fill=fill,
               stroke_width=int(spec.get("stroke_width", 0)), stroke_fill=stroke_fill)

    return im


def _frame_lower_third(spec: dict, t: float, dur: float) -> Image.Image:
    """Lower-third name+title card. Spec needs `name` + `title`."""
    w, h = spec.get("size", [1080, 220])
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f_name = _font(spec.get("font", "Helvetica"), int(spec.get("name_size", 72)))
    f_title = _font(spec.get("font", "Helvetica"), int(spec.get("title_size", 40)))
    name = spec.get("name", "Name")
    title = spec.get("title", "Title")

    anim_dur = float(spec.get("anim_duration", 0.6))
    p_in = min(1.0, t / anim_dur)
    p_out = min(1.0, max(0.0, (dur - t) / anim_dur))
    alpha = int(255 * p_in * p_out)

    # Bar background
    bar_h = int(h * 0.6)
    bar_y = h - bar_h - 20
    slide = (1 - p_in) * w * 0.6
    bar_x = -slide
    bg = _hex_to_rgba(spec.get("bar_color", "#000000bb"))
    bg = (bg[0], bg[1], bg[2], min(255, int(bg[3] * (alpha / 255))))
    d.rounded_rectangle([(bar_x, bar_y), (bar_x + w * 0.7, bar_y + bar_h)], radius=12, fill=bg)

    fg = _hex_to_rgba(spec.get("color", "#ffffff"))
    fg = (fg[0], fg[1], fg[2], alpha)
    d.text((bar_x + 30, bar_y + 20), name, font=f_name, fill=fg)
    d.text((bar_x + 30, bar_y + 30 + f_name.size), title, font=f_title, fill=fg)
    return im


def render(spec: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    fps = int(spec.get("fps", 30))
    dur = float(spec["duration"])
    n_frames = int(round(dur * fps))
    kind = spec.get("kind", "text")
    aid = spec.get("id", "anim")

    frame_fn = _frame_text if kind != "lower_third" else _frame_lower_third

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for i in range(n_frames):
            t = i / fps
            im = frame_fn(spec, t, dur)
            im.save(tmp / f"{i:05d}.png")

        out = out_dir / f"{aid}.mov"
        # ProRes 4444 keeps alpha; broadly supported by ffmpeg movie source filter
        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-framerate", str(fps),
             "-i", str(tmp / "%05d.png"),
             "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
             str(out)],
            check=True,
        )
    print(f"[pil_runner] wrote {out} ({n_frames} frames, {kind})", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("work/overlays"))
    args = ap.parse_args()
    spec = json.loads(args.spec.read_text())
    out = render(spec, args.out_dir)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
