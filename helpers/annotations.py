"""Annotation overlays — generate ffmpeg filter snippets for highlights, arrows, badges.

Annotations are applied in post (over clean screen captures), not baked in.

Supported annotations:

    spotlight     — dim everything outside a rect, full bright inside
    box           — colored bordered rectangle overlay
    arrow         — PIL-rendered arrow PNG pointing to target
    badge         — circular numbered indicator (1, 2, 3, ...)
    label         — text label, optional background pill

This module produces:
    1. Asset PNGs (arrows, badges, labels) in work/overlays/
    2. ffmpeg overlay filter snippets the composer can splice into the filter graph

Usage:
    uv run python helpers/annotations.py render <annotations.json> --out-dir work/overlays
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _font(size: int):
    try:
        return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size)
    except Exception:
        return ImageFont.load_default()


def render_badge(n: int, out: Path, size: int = 72, fg=(255, 255, 255), bg=(0, 122, 255, 230)) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    pad = 8
    w = size + pad * 2
    im = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([(pad, pad), (pad + size, pad + size)], fill=bg, outline=(255, 255, 255, 240), width=3)
    f = _font(int(size * 0.55))
    text = str(n)
    bbox = d.textbbox((0, 0), text, font=f)
    tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
    d.text((w / 2 - tw / 2 - bbox[0], w / 2 - th / 2 - bbox[1]), text, font=f, fill=fg)
    im.save(out)
    return out


def render_arrow(out: Path, length: int = 240, angle: float = 0, color=(255, 220, 100, 240)) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    thick = 8
    head = 32
    pad = head + 4
    w = length + pad * 2
    h = pad * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cy = h // 2
    x0 = pad
    x1 = pad + length - head
    d.line([(x0, cy), (x1, cy)], fill=color, width=thick)
    d.polygon([(x1, cy - head // 2), (x1 + head, cy), (x1, cy + head // 2)], fill=color)
    # Rotation if requested
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    im.save(out)
    return out


def render_label(text: str, out: Path, fontsize: int = 32, bg=(0, 0, 0, 180), fg=(255, 255, 255, 240)) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    f = _font(fontsize)
    # Measure
    pad_x, pad_y = 18, 10
    tmp = Image.new("RGBA", (10, 10))
    bbox = ImageDraw.Draw(tmp).textbbox((0, 0), text, font=f)
    tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
    w, h = tw + pad_x * 2, th + pad_y * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([(0, 0), (w - 1, h - 1)], radius=10, fill=bg)
    d.text((pad_x - bbox[0], pad_y - bbox[1]), text, font=f, fill=fg)
    im.save(out)
    return out


def spotlight_filter(x: int, y: int, w: int, h: int, dim: float = 0.5) -> str:
    """Return ffmpeg filter that dims everything outside a rect at (x,y,w,h)."""
    # Approximate: lumakey is fragile; simplest is overlay a black layer with a transparent
    # cutout. Cheaper alternative: drawbox with rect-aware luma scale via multiply.
    # We'll use a single blend: split → eq dimmer → overlay original rect on top.
    return (
        f"[{{IN}}]split=2[orig][dim_in];"
        f"[dim_in]colorchannelmixer=aa={dim}[dim];"
        f"[dim][orig]overlay=enable='between(t,{{T0}},{{T1}})':x={x}:y={y}:"
        f"format=auto:eof_action=pass[{{OUT}}]"
    )


def render(annotations: list[dict], out_dir: Path) -> dict:
    """Render PNG assets for each annotation. Returns metadata."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[dict] = []
    for ann in annotations:
        kind = ann["type"]
        aid = ann.get("id") or kind
        if kind == "badge":
            p = out_dir / f"{aid}.png"
            render_badge(int(ann["n"]), p, size=int(ann.get("size", 72)))
            rendered.append({**ann, "asset": str(p)})
        elif kind == "arrow":
            p = out_dir / f"{aid}.png"
            render_arrow(p, length=int(ann.get("length", 240)), angle=float(ann.get("angle", 0)))
            rendered.append({**ann, "asset": str(p)})
        elif kind == "label":
            p = out_dir / f"{aid}.png"
            render_label(ann["text"], p, fontsize=int(ann.get("fontsize", 32)))
            rendered.append({**ann, "asset": str(p)})
        else:
            rendered.append({**ann, "asset": None})
    return {"rendered": rendered}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["render"])
    ap.add_argument("annotations", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("work/overlays"))
    args = ap.parse_args()
    anns = json.loads(args.annotations.read_text())
    result = render(anns, args.out_dir)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
