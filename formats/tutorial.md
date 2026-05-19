# Format: tutorial — 16:9 fullscreen + corner head-cam

Long-form how-to / walk-through. Screen recording is the primary canvas; head-cam sits in
a corner. Pacing is VO-locked (screen freezes/speeds to match narration).

## Output spec

- **Resolution:** 1920×1080, 30 fps, h264 high@4.2, CRF 20
- **Layout:** Fullscreen screen recording + bottom-right head-cam (320×180, rounded corners, 24px margin)
- **Captions:** Sentence-case 1-line, bottom-bar (40px tall, 80% opacity black), Inter 48
- **Cuts:** Cross-fade (0.4s) on section boundaries; hard cuts within a section
- **Music:** Quiet bed (−32 LUFS) under voice, no sidechain (long-form doesn't need pumping)

## Pipeline

1. **Script.** Use `templates/script.tutorial.md` — section-based outline w/ "show this then say this" beats.
2. **Capture screen.** `scripts/record_pages.js` for web, `scripts/record_desktop.sh` for native, `scripts/record_terminal.sh` for CLI. Capture clean (no annotations).
3. **Capture head-cam.** Webcam recording or import existing. Loudnorm voice to −16 LUFS.
4. **Transcribe + refine.** Standard.
5. **EDL pass.** Section boundaries from script → cross-fade points. Within-section beats → hard cuts.
6. **Auto-pacing.** Each VO beat has a required screen action span. If screen action finished early → freeze-fill with subtle ken-burns. If screen took too long → speed-ramp the non-narrated tail to 1.5×.
7. **Annotations.** Highlights, arrows, numbered step badges (1, 2, 3) for each click. Cursor smoothing via `helpers/annotations.py`.
8. **Smart zoom.** Element-aware zoom-in on UI targets via Playwright bounding boxes; saliency-based for desktop/terminal.
9. **Chapters.** Auto-generate `chapters.txt` for YouTube from section boundaries.
10. **Self-eval.** Standard + chapter timestamps match section boundaries.

## Section structure (default)

```
[0:00] Intro       (10s)  — what you'll learn, why it matters
[0:10] Setup       (60s)  — install / sign in / prerequisites
[1:10] Walkthrough (4-8m) — main content, broken into steps
[?:??] Recap       (30s)  — what you accomplished
[?:??] Outro       (15s)  — next video / CTA
```

## Head-cam corner placement

| Corner | When |
|---|---|
| Bottom-right | Default. Most natural read for left-to-right content. |
| Bottom-left | When UI's primary controls live on the right. |
| Top-right | When the user is showing terminal output that fills the bottom. |

Never overlap critical UI. If you can't find a non-overlapping corner, drop the head-cam
for that section and bring it back when there's room.
