# Format: square — 1:1 single-panel

For LinkedIn, Twitter, and Instagram feed posts where vertical doesn't render well.

## Output spec

- **Resolution:** 1080×1080, 30 fps, h264 high@4.2, CRF 19
- **Layout:** Single-panel (full bleed). Talking head, screen recording, or graphic overlay.
- **Captions:** 3-word UPPERCASE chunks (Helvetica Bold 60), center-frame, white fill, thin black outline
- **Cuts:** Hard cuts
- **Length:** Default 30s, max 90s (LinkedIn cap before truncation)
- **Music:** Optional bed at −26 LUFS, sidechain ducked

## Pipeline

Same as reel format minus the split-screen layout — single panel does crop-to-fill on
whatever source is provided. Captions live center-frame instead of mid-seam.

## When to use

- **LinkedIn post** — square renders best in the feed; 9:16 gets cropped to 1:1 anyway
- **Twitter video** — autoplays better at 1:1
- **Instagram feed** (not Reels) — 1:1 is the cleanest crop
- **Reposts of a vertical reel** with the bottom-third cropped for platforms that don't show full 9:16

## Defaults

```
caption_position: center (Alignment 5 in ASS)
caption_chunk: 3
caption_case: UPPER
cut_style: hard
zoom_punches: 1.00–1.15x (gentler than reel format)
```
