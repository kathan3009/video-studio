# Format: reel — vertical 9:16 split-screen

Authoritative rules for the **reel** format. Loaded by the top-level `SKILL.md` whenever
the user asks for a Reel / TikTok / Short / 9:16 vertical post.

> If a rule here contradicts a global default in `SKILL.md`, this file wins for reel jobs.

## Output spec (non-negotiable)

- **Resolution:** 1080×1920, 30 fps, h264 high@4.2, CRF 19, yuv420p, AAC 192 kbit/s, +faststart
- **Layout:** Two stacked 1080×960 panels — screen recording **top**, talking head **bottom**. Swap only on explicit request.
- **No black bars between panels.** Crop-to-fill, never letterbox.
- **Captions** sit on the seam (Alignment 5), 3-word UPPERCASE chunks (Helvetica Bold 64, white fill, thin black outline, soft shadow).
- **Cuts** are hard. Reserve `xfade` for slow lifestyle vibes only.

## Pipeline (reel-specific)

1. **Talking-head source.** Existing file in `cwd` → use it. None → offer `templates/script.reel.md` and stop until they record one.
2. **Product shots.** None → simple reel (full-screen head). One URL → screen-top + head-bottom. Two+ URLs → top panel hard-cuts between them, aligned to VO.
3. **Auth.** If any URL requires login, get creds in chat, record via `scripts/record_pages.js` with the `auth` block — handles single- and two-step flows.
4. **Music vibe.** Default for tech demos: high-energy electronic (Voltaic / EDM). Lifestyle: upbeat acoustic. Start music ≥ 8 s into the track to skip soft intros unless the user picks the file.
5. **Transcribe & refine.** `helpers/transcribe.py` → raw SRT → `helpers/refine_srt.py` fixes brand names, domains, jargon → `source.refined.srt`. **Never burn captions from the raw SRT.**
6. **Plan cuts.** EDL planner aligns top-panel cuts to VO (URL mention → show URL; feature mention → show feature). Bottom panel gets per-segment zoom levels: 1.00–1.06× normal flow, 1.13–1.20× on emphasis beats. Each zoom change is a visible punch.
7. **Beat snap (optional).** `scripts/detect_bpm.py` → snap planned cut times to nearest beat within ±0.15 s. VO sync wins over beat sync.
8. **Captions.** `scripts/srt_to_ass.py work/source.refined.srt work/source.ass 3 64`. Override chunk size / fontsize only on request.
9. **Compose.** Build from `scripts/build.sh.template` — fill `TOP_CUTS`, `USER_CUTS`, music offset, run.
10. **Self-eval.** `helpers/self_eval.py` extracts a frame at every cut boundary, verifies no black-bar at the seam (strip y=920–1000), no caption overflow (120 px L/R margins), LUFS voice mean −22 to −16 dB. Up to 3 fix attempts.

## Layout math

| Source aspect | Source size | After `scale=-2:960` | Action |
|---|---|---|---|
| 16:10 (typical browser cap) | 1280×800 | 1536×960 | `crop=1080:960` |
| 3:2 (mac screen) | 1620×1080 | 1440×960 | `crop=1080:960` |
| 16:9 (full HD cam) | 1920×1080 | 1707×960 | `crop=1080:960` |
| 9:16 (phone-shot) | 1080×1920 | 540×960 | `pad=1080:960` — only time padding is OK |

### Zoom math (bottom panel)

| Zoom | scale=-2:H | Visible source |
|---|---|---|
| 1.00× | -2:960 | 100% |
| 1.04× | -2:998 | 96.2% |
| 1.06× | -2:1018 | 94.3% |
| 1.08× | -2:1037 | 92.6% |
| 1.10× | -2:1056 | 90.9% |
| 1.13× | -2:1085 | 88.5% |
| 1.15× | -2:1104 | 87.0% |
| 1.20× | -2:1152 | 83.3% |

Per-segment pattern:
```
[0:v]trim=<start>:<end>,setpts=PTS-STARTPTS,
     scale=-2:<960*Z>:flags=lanczos,
     crop=1080:960,
     setsar=1,format=yuv420p[seg_N];
```
Then `concat=n=N:v=1:a=0` all segments. Audio passes through untouched.

## Audio pipeline

```
voice (source) → highpass=80 → loudnorm I=-14 LRA=11 TP=-1.5
       ↓ split
  [voice_sc] ─── sidechain trigger ───┐
  [voice_mix] ───────────────────────┐│
                                     ││
music → atrim → loudnorm I=-26 ──[music_norm]──[sidechaincompress]──[music_ducked]
                                                                          ↓
  [voice_mix] + [music_ducked] → amix (normalize=0) → afade in/out → [aout]
```

- `highpass=f=80` removes mic rumble. Don't go higher or you lose voice warmth.
- Voice target `I=-14:LRA=11:TP=-1.5` (Instagram). For TikTok use `I=-16`.
- Sidechain: `threshold=0.04:ratio=10:attack=10:release=400:level_sc=1`. Raise ratio to 15 for harder ducking; raise release to 600 if music pumps.
- `amix=normalize=0` — without it, ffmpeg halves both inputs and voice ends up quiet.

## Verification checklist

- [ ] `ffprobe reel.mp4` shows 1080×1920, 30 fps, h264, aac
- [ ] `volumedetect` voice mean −22 to −16 dB, max ≤ −1 dB
- [ ] Frame at t≈0.1s shows opening composition correctly
- [ ] Frame at every planned cut shows the expected content
- [ ] Strip across the seam (y=920–1000) is contiguous, no black gap
- [ ] Caption at a long-cue moment stays within 80 px of either edge
- [ ] CC-BY music attribution surfaced in the final reply to user

## Lessons learned (don't relearn)

- **Vanilla brew ffmpeg has no libass** → install `ffmpeg-full`; binary at `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg`.
- **Playwright records WebM only** → accept it, trim in the main ffmpeg pass.
- **Two-step logins are normal.** SaaS apps hide password fields until after email submit. `record_pages.js` handles this.
- **First ~15s of a screen recording is login/redirect noise** → trim via the per-cut `trim_start`, don't re-record.
- **`subtitles=` filter chokes on commas in `force_style`** → use `ass=` filter with a pre-built ASS file.
- **The `ass` filter rejects multi-line `filter_complex` with leading whitespace** → put filter_complex on one line via a bash variable.
- **Whisper proper-noun errors are not optional to fix.** Burning a wrong brand name in big white letters wastes the whole reel.
- **Slow zoom kills pacing.** "More energy" = remove slow zooms, replace with zoom *punches* between segments.
