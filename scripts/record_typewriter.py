"""Render code-typing animation as a transparent .mov — no live editor required.

Renders an editor-style pane (with syntax highlighting via pygments) typing the
supplied code at a configurable WPM. Output is a transparent ProRes 4444 .mov so it
composites cleanly over any background.

Inputs:
    --code <path>      file to render
    --lang <name>      language hint (auto-detected from extension otherwise)
    --wpm <int>        typing rate (default: 240)
    --theme <name>     monokai (default) | github-dark | one-dark | dracula | solarized-dark
    --width <int>      pane width in px (default: 1280)
    --height <int>     pane height in px (default: 720)
    --font-size <int>  monospace font size (default: 28)
    --out <path>       output .mov

Usage:
    uv run python scripts/record_typewriter.py --code app.py --lang python --out work/code.mov
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from pygments import lex
    from pygments.lexers import get_lexer_by_name, guess_lexer_for_filename
    from pygments.styles import get_style_by_name
    from pygments.token import Token
    HAS_PYGMENTS = True
except Exception:
    HAS_PYGMENTS = False


FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
if not Path(FFMPEG).exists():
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


MONO_FONTS = [
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "/Library/Fonts/SF-Mono-Regular.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def _mono_font(size: int):
    for f in MONO_FONTS:
        if Path(f).exists():
            try:
                return ImageFont.truetype(f, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _theme_colors(name: str) -> dict:
    """Return (bg, fg, accent) plus token color map. Hand-tuned to avoid pygments dep at runtime."""
    palettes = {
        "monokai":  {"bg": (39, 40, 34), "fg": (248, 248, 242),
                     "Keyword": (249, 38, 114), "String": (230, 219, 116),
                     "Number": (174, 129, 255), "Comment": (117, 113, 94),
                     "Name.Function": (166, 226, 46), "Name.Class": (102, 217, 239),
                     "Operator": (249, 38, 114)},
        "github-dark": {"bg": (13, 17, 23), "fg": (201, 209, 217),
                     "Keyword": (255, 123, 114), "String": (165, 214, 255),
                     "Number": (121, 192, 255), "Comment": (139, 148, 158),
                     "Name.Function": (210, 168, 255), "Name.Class": (255, 166, 87),
                     "Operator": (255, 123, 114)},
        "one-dark": {"bg": (40, 44, 52), "fg": (171, 178, 191),
                     "Keyword": (198, 120, 221), "String": (152, 195, 121),
                     "Number": (209, 154, 102), "Comment": (92, 99, 112),
                     "Name.Function": (97, 175, 239), "Name.Class": (229, 192, 123),
                     "Operator": (198, 120, 221)},
        "dracula": {"bg": (40, 42, 54), "fg": (248, 248, 242),
                     "Keyword": (255, 121, 198), "String": (241, 250, 140),
                     "Number": (189, 147, 249), "Comment": (98, 114, 164),
                     "Name.Function": (80, 250, 123), "Name.Class": (139, 233, 253),
                     "Operator": (255, 121, 198)},
        "solarized-dark": {"bg": (0, 43, 54), "fg": (131, 148, 150),
                     "Keyword": (133, 153, 0), "String": (42, 161, 152),
                     "Number": (211, 54, 130), "Comment": (88, 110, 117),
                     "Name.Function": (38, 139, 210), "Name.Class": (181, 137, 0),
                     "Operator": (133, 153, 0)},
    }
    return palettes.get(name, palettes["monokai"])


def _tokenize(code: str, lang: str | None, fname: str | None) -> list[tuple[str, str]]:
    """Return list of (token_class, text). Falls back to flat tokens without pygments."""
    if not HAS_PYGMENTS:
        return [("Text", code)]
    try:
        if lang:
            lexer = get_lexer_by_name(lang, stripnl=False)
        elif fname:
            lexer = guess_lexer_for_filename(fname, code, stripnl=False)
        else:
            from pygments.lexers import guess_lexer
            lexer = guess_lexer(code, stripnl=False)
    except Exception:
        return [("Text", code)]
    out: list[tuple[str, str]] = []
    for tok_type, text in lex(code, lexer):
        # Map token type to a short string for our palette lookup
        ttype_str = str(tok_type).replace("Token.", "")
        out.append((ttype_str, text))
    return out


def _draw_pane(width: int, height: int, font_size: int, theme: dict, line_height: int) -> Image.Image:
    """Draw the editor chrome (rounded corner + traffic-light buttons)."""
    pad = 24
    bg = theme["bg"]
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Rounded panel
    d.rounded_rectangle([(0, 0), (width - 1, height - 1)], radius=18, fill=(*bg, 255))
    # Title bar (40 px)
    bar_h = 40
    d.rounded_rectangle([(0, 0), (width - 1, bar_h)], radius=18, fill=(max(0, bg[0] - 6), max(0, bg[1] - 6), max(0, bg[2] - 6), 255))
    # Traffic light buttons
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = 22 + i * 24
        cy = bar_h // 2
        d.ellipse([(cx - 7, cy - 7), (cx + 7, cy + 7)], fill=color)
    return im


def _color_for_token(ttype: str, theme: dict) -> tuple:
    # Walk specificity: "Name.Function" → try "Name.Function", then "Name", else fg
    parts = ttype.split(".")
    for k in (".".join(parts[:i]) for i in range(len(parts), 0, -1)):
        if k in theme:
            return (*theme[k], 255)
    return (*theme["fg"], 255)


def _render_frame(canvas: Image.Image, tokens: list[tuple[str, str]], n_chars: int,
                  font, theme: dict, line_height: int, pane_top: int, pane_left: int) -> Image.Image:
    """Render `n_chars` characters of `tokens` onto `canvas`. Returns a copy."""
    out = canvas.copy()
    d = ImageDraw.Draw(out)
    x = pane_left; y = pane_top
    consumed = 0
    for ttype, text in tokens:
        if consumed >= n_chars:
            break
        # Take up to remaining chars from this token
        take = min(len(text), n_chars - consumed)
        substr = text[:take]
        consumed += take
        for ch in substr:
            if ch == "\n":
                x = pane_left
                y += line_height
                continue
            color = _color_for_token(ttype, theme)
            d.text((x, y), ch, font=font, fill=color)
            try:
                w = font.getlength(ch)
            except Exception:
                w = font.getbbox(ch)[2]
            x += w
    # Cursor (vertical bar at current pos)
    cursor_color = (*theme["fg"], 220)
    d.line([(x, y), (x, y + line_height - 4)], fill=cursor_color, width=2)
    return out


def render(code: str, lang: str | None, wpm: int, theme_name: str, size: tuple[int, int],
           font_size: int, out: Path, fname: str | None = None) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    width, height = size
    theme = _theme_colors(theme_name)
    font = _mono_font(font_size)
    line_height = font_size + 6
    fps = 30

    # Typing rate: WPM × 5 chars/word ÷ 60s/min = chars per second
    cps = wpm * 5 / 60.0
    chars_per_frame = max(1, cps / fps)

    tokens = _tokenize(code, lang, fname)
    total_chars = sum(len(t) for _, t in tokens)
    total_frames = int(total_chars / chars_per_frame) + int(fps * 1.0)  # +1s hold

    canvas = _draw_pane(width, height, font_size, theme, line_height)
    pane_top = 60
    pane_left = 28

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for i in range(total_frames):
            n = min(total_chars, int((i + 1) * chars_per_frame))
            frame = _render_frame(canvas, tokens, n, font, theme, line_height, pane_top, pane_left)
            frame.save(tmp / f"{i:05d}.png")

        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-framerate", str(fps),
             "-i", str(tmp / "%05d.png"),
             "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
             str(out)],
            check=True,
        )
    print(f"[record_typewriter] wrote {out} ({total_frames} frames @ {wpm} wpm)", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", type=Path, required=True)
    ap.add_argument("--lang", default=None)
    ap.add_argument("--wpm", type=int, default=240)
    ap.add_argument("--theme", default="monokai")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--font-size", type=int, default=28)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    render(args.code.read_text(), args.lang or args.code.suffix.lstrip("."),
           args.wpm, args.theme, (args.width, args.height), args.font_size, args.out,
           fname=str(args.code))
    return 0


if __name__ == "__main__":
    sys.exit(main())
