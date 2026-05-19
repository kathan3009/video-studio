# Format: explainer — 16:9 product-demo with annotations

Mid-form (60–180s) product explainer. Annotated screen recording is the primary canvas;
head-cam in the corner; VO drives pacing. Higher production value than `tutorial` —
more zooms, more highlights, optional animation overlays.

## Output spec

- **Resolution:** 1920×1080, 30 fps, h264 high@4.2, CRF 19
- **Layout:** Fullscreen annotated screen + corner head-cam (180×320, top-right by default)
- **Captions:** Lower-third 1-line, sentence case, Helvetica 56, **karaoke word-highlight** (active word in amber)
- **Cuts:** Mixed — hard cuts on emphasis beats, beat-synced where music allows
- **Music:** Cinematic-build under voice, sidechain ducked

## Pipeline

1. **Script.** `templates/script.explainer.md` — 90/120/180s beat-budget templates. Hook → context → demo → CTA.
2. **Storyboard.** `helpers/storyboard.py` maps each VO beat to a screen action: page, element, action (click/hover/scroll), highlight target, zoom rect.
3. **Capture clean.** Playwright runs the storyboard without any annotations. Captures element bounding boxes into `metadata.json` so post-processing knows what to highlight.
4. **VO.** OpenAI TTS by default (voices: `nova`, `onyx`, `alloy`) — or live-record if user prefers.
5. **Transcribe + refine.** Standard.
6. **EDL pass.** LLM plans:
   - per-beat zoom (element-aware, ramp 1.0→1.4× over VO span)
   - per-beat highlight (spotlight = 50% dim mask + target rect full-bright)
   - per-beat cursor path (bezier from off-screen → target rect)
   - per-beat animation triggers (`[overlay:fancy-curve]` → sub-agent)
7. **Render with annotations.** `helpers/annotations.py` composites highlights/arrows/cursor/badges onto the clean capture as ffmpeg overlay tracks.
8. **Self-eval.** Highlights actually overlap their target rect? Cursor lands on the clicked element? Zoom doesn't crop critical UI?

## Storyboard schema

```json
{
  "beat_id": "B07",
  "vo_span": [23.4, 28.1],
  "vo_text": "click on findings to drill into each vulnerability",
  "source": "browser",
  "url": "https://app.example.com/findings",
  "action": "click_then_hover",
  "target_selector": "[data-test=findings-row]:first-child",
  "post": {
    "highlight": "target_selector",
    "zoom_to": "target_selector",
    "zoom_factor": 1.4,
    "cursor": "smooth_to_target"
  }
}
```

## Auto-pacing rules

- If product action finishes before VO span ends → freeze-frame fill with subtle ken-burns (1.0→1.05× over remaining span).
- If product action runs longer than VO span → speed-ramp the non-narrated tail to ≤ 1.5×.
- Never speed-ramp during a VO beat — narration must always play at normal speed.

## Defaults

```
default_zoom: element_aware, 1.0 → 1.3x (ramp over full VO span)
default_highlight: spotlight (50% dim mask, target rect at full brightness)
default_cursor: smoothed simulated (bezier path)
default_pacing: vo_locked
default_overlay_position: lower-third for captions, upper-third for callouts
```
