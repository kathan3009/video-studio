# Project — Pentest Copilot Enterprise launch reel

Created: 2026-05-19
Format: reel (9:16)
Duration: 56.84s

## Brief

Launch announcement for Pentest Copilot Enterprise — going public at copilot.bugbase.ai.
Split-screen reel: product screen recording top, talking-head bottom, zoom punches on
emphasis beats, music sidechained under voice.

## Sources

- Talking head: `source.mov` (1620×1080, 56.84s)
- Screen recording external: `explainer_external_v1.mp4` (1920×1080, 129s)
- Screen recording internal: `explainer_internal_v1.mp4` (1920×1080, 120s)
- Music: `assets/voltaic.mp3` (start at 8.0s to skip intro)

## Pipeline run

1. **Transcribe** — `helpers/transcribe.py` source.mov → 12 cues, 128 words (small.en model)
2. **Refine SRT** — `helpers/refine_srt.py` → canonical "Pentest Copilot" branding, 14 cues
3. **Pack takes** — `helpers/pack_takes.py` → `work/takes_packed.md`
4. **EDL** — 11 segments per panel, mapped to cue boundaries, zoom escalates on emphasis beats
5. **Captions** — `helpers/caption_style.py` profile `reel_pop_3word` → 45 ASS events
6. **Compose** — `helpers/compose.py` → `build.sh` (single ffmpeg invocation)
7. **Render** — `bash build.sh` → `edit/final.mp4` (20.1 MB, 1708 frames, 2.96 Mbit/s)
8. **Self-eval** — PASS (audio mean −20.5 dB, peak −4.3 dB, seam clean at 3 sample times)
9. **Publish** — multi-aspect masters + thumbnail + per-platform captions

## Style choices

- Color grade: `neutral_punch` on talking head, `cool_clean` / `punchy_tech` / `vibrant` on screen panels (escalating energy)
- Zoom: 1.00× → 1.20× on the "power of AI / security / engineering" climax
- Caption profile: 3-word UPPERCASE on the seam, Helvetica Bold 64
- Audio: voice loudnormed to −14 LUFS, music to −26 LUFS, sidechain ducking (ratio 10)

## Outputs

| File | Size | Purpose |
|---|---|---|
| `edit/final.mp4` | 21 MB | Master 9:16 reel (Instagram Reels, TikTok, Shorts) |
| `edit/final_1x1.mp4` | 9 MB | Square for LinkedIn, Twitter, Instagram feed |
| `edit/final_16x9.mp4` | 10 MB | Landscape (re-cropped) |
| `edit/thumbnail.png` | 800 KB | Auto-picked best frame |
| `edit/caption.{instagram,tiktok,youtube,twitter}.txt` | — | Per-platform copy |
| `edit/attribution.txt` | — | Music attribution stub |
| `edit/eval.json` | — | Self-eval verdict (PASS) |

## Decisions logged

- Skipped TTS — `OPENAI_API_KEY` not set, talking-head voice is the VO directly from source.mov
- Used existing refined SRT from prior reel-editor run (canonical "Pentest" capitalization preserved)
- Music start offset 8.0s (skips soft intro)
- 11 cuts per panel — matches the natural phrase boundaries from the refined SRT
