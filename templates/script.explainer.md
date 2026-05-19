# Pre-recording script — explainer (16:9, 90-180s)

Format: hook → context → demo → CTA. Annotated screen recording is the primary canvas;
talking head in the corner. VO drives pacing.

## Beat budget (180s)

| Beat | Duration | Words (150 wpm) | Job |
|---|---|---|---|
| Hook | 0–8s | ~20 | Stop the scroll. Pattern interrupt or specific outcome. |
| Context | 8–25s | ~40 | The problem this solves. Stakes. Who it's for. |
| Demo  | 25–155s | ~325 | The product in action, 3–5 beats with [show:] annotations. |
| CTA | 155–175s | ~50 | URL + verb. Low-friction next step. |
| Tail | 175–180s | ~12 | Hook callback. Leave them with the promise. |

For 90s: halve the demo budget to 60s with 2–3 beats.

## Working draft

```
[0:00] HOOK
  >> ___________________________________________________________
  >> ___________________________________________________________

[0:08] CONTEXT
  >> ___________________________________________________________
  >> ___________________________________________________________

[0:25] DEMO BEAT 1 [show: <feature/url>] [highlight: <element>] [zoom: 1.3x]
  >> ___________________________________________________________

[0:??] DEMO BEAT 2 [show: ...]
  >> ___________________________________________________________

[0:??] DEMO BEAT 3 [show: ...]
  >> ___________________________________________________________

[2:35] CTA
  >> Go to ___________________________________________________
  >> Then ___________________________________________________

[2:55] TAIL
  >> ___________________________________________________________
```

## Inline annotation syntax

The script supports these markers that the EDL planner reads:

- `[pause-500ms]` — insert silence in VO
- `[emphasize: word]` — TTS emphasis + caption highlight + optional zoom punch
- `[show: <feature or url>]` — what screen recording target this beat needs
- `[highlight: <element>]` — element to spotlight (refers to data-test selectors in product memory)
- `[zoom: 1.4x]` — explicit zoom factor override for this beat
- `[overlay: <concept>]` — animation sub-agent renders an overlay (Manim/Remotion/PIL)
- `[voice: alloy]` — override TTS voice for one block

## Tips

- Each demo beat should be one **single thing** the viewer should see. Don't pack two
  features into one beat — split into two beats.
- Match beat duration to the action's natural length. If a feature takes 8s to
  demonstrate, give that beat 8s of VO. Don't talk over slow loads.
- Use `[show: <feature>]` even if the feature lives at a non-obvious URL — the storyboard
  step resolves it against product memory.
- For multilingual exports, write the script in your strongest language; the refine step
  handles translation downstream.
