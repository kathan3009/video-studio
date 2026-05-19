# Pre-recording script — tutorial (16:9, 4-10 minutes)

Format: intro → setup → walkthrough (section per step) → recap → outro. Long-form how-to.
Screen recording is the canvas; head-cam in corner.

## Section template (repeat per step)

```
[STEP N: title]
  Goal: <one sentence — what the viewer accomplishes by the end>
  Prereqs: <anything they need from prior steps>

  [show: <feature/url>]
  >> VO line 1
  >> VO line 2

  [click: <element>] [badge: N]
  >> "Click here…"

  [highlight: <element>]
  >> "Notice that…"

  [pause-1s]
  >> "Now we…"
```

## Default outline (override per project)

```
[INTRO]                                                10s
  Goal: tell viewer what they'll learn, why it matters

[STEP 1: SETUP]                                        60s
  Goal: install / sign in / prerequisites

[STEP 2: <first task>]                                 90s
  Goal: ___

[STEP 3: <second task>]                                90s
  Goal: ___

[STEP 4: <third task>]                                 90s
  Goal: ___

[RECAP]                                                30s
  Goal: list what was accomplished

[OUTRO + CTA]                                          15s
  Goal: next video / sub link / docs link
```

## Section boundaries become chapters

Each `[STEP N: title]` line becomes a chapter timestamp in the published YouTube
`chapters.txt`. Title it for SEO.

## Inline annotation syntax

See `script.explainer.md` for the full syntax. Tutorials add:

- `[badge: N]` — numbered step indicator (1, 2, 3, …) burned into the screen recording
- `[freeze-frame-until: end]` — pause screen action and hold until VO finishes the beat
