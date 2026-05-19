# Example: Sentinel / Pentest Copilot launch reel

Real worked example of the full video-studio pipeline. A 56.84s vertical 9:16 reel
announcing the public launch of **Pentest Copilot Enterprise** at copilot.bugbase.ai.

## What's in this folder

```
sentinel_reel/
├── README.md             # this file
├── edl.json              # the EDL the agent built — copy & adapt for your own reel
├── source.refined.srt    # brand-name-refined transcript (canonical "Pentest" casing)
├── takes_packed.md       # the LLM's primary reading surface
├── project.md            # session memory snapshot
├── final.mp4             # the rendered output (21 MB, 56.84s, 1080×1920)
└── thumbnail.png         # auto-picked best frame
```

## How this reel was made

The user dropped raw footage in a folder and said *"edit these into a 60s reel."*

1. **Transcribe** — `helpers/transcribe.py source.mov` → 12 cues, 128 words (faster-whisper small.en)
2. **Refine** — agent read the raw SRT + the bugbase brand context → canonical
   "Pentest Copilot" casing applied → 14 refined cues
3. **Pack** — `helpers/pack_takes.py work/` → `takes_packed.md` (1.2 KB)
4. **EDL** — agent reasoned over the packed transcript and emitted [`edl.json`](edl.json) — 11
   segments per panel, zoom escalating 1.00× → 1.20× on the "power of AI / security /
   engineering" climax beat, color grade escalating cool_clean → punchy_tech → vibrant
5. **Captions** — `helpers/caption_style.py build … --profile reel_pop_3word` → 45 ASS
   events with 3-word UPPERCASE chunks on the panel seam
6. **Compose** — `helpers/compose.py build work/edl.json` emitted `build.sh` with the
   full ffmpeg filter graph (one invocation, single pass)
7. **Render** — `bash build.sh` → `edit/final.mp4`
8. **Self-eval** — PASS (audio mean −20.5 dB, peak −4.3 dB, seam clean at 3 sample times)
9. **Publish** — multi-aspect masters (1×1, 16×9) + thumbnail + per-platform captions
   + music attribution

## To reproduce on your machine

You'll need the raw footage (not committed — large files). Put your own talking-head
in `source.mov` and screen recordings somewhere reachable, then:

```bash
cd <your-folder>
PYTHONPATH=~/Developer/video-studio ~/Developer/video-studio/.venv/bin/python \
    ~/Developer/video-studio/helpers/transcribe.py source.mov --out-dir work --model small.en

# (refine SRT — agent does this in conversation; canonical brand names go here)

PYTHONPATH=~/Developer/video-studio ~/Developer/video-studio/.venv/bin/python \
    ~/Developer/video-studio/helpers/caption_style.py build work/source.refined.srt \
    --profile reel_pop_3word --out work/captions.ass --play-res 1080:1920

# adapt edl.json to your source filenames + cue boundaries
PYTHONPATH=~/Developer/video-studio ~/Developer/video-studio/.venv/bin/python \
    ~/Developer/video-studio/helpers/compose.py build work/edl.json --out build.sh

bash build.sh

PYTHONPATH=~/Developer/video-studio ~/Developer/video-studio/.venv/bin/python \
    ~/Developer/video-studio/helpers/self_eval.py work/edl.json edit/final.mp4

PYTHONPATH=~/Developer/video-studio ~/Developer/video-studio/.venv/bin/python \
    ~/Developer/video-studio/helpers/publish.py bundle edit/final.mp4 work/edl.json
```

## What to look at in the EDL

A few things in [`edl.json`](edl.json) are worth studying for your own reels:

- **Zoom escalation**: `scale_height` rises from 960 (1.00×) on early beats to 1152
  (1.20×) on the "power of AI" climax — each step is a visible "punch cut"
- **Grade escalation**: opening segments use `cool_clean` for product UI; emphasis
  beats jump to `punchy_tech` and the climax sits on `vibrant`
- **VO-locked cuts**: every top-panel cut aligns to a refined-SRT phrase boundary, so
  the visible product matches what the VO is saying
- **Music start offset**: `audio.music_start = 8.0` skips the soft intro of voltaic.mp3
  — pick a value that makes the music feel like it "started already" when the reel begins

## Self-eval output (PASS)

See `edit/eval.json` (not committed to the example — generated per render). Key checks:

| Check | Threshold | Actual |
|---|---|---|
| Resolution | 1080×1920 | ✓ 1080×1920 |
| Duration | ≤ 0.2s drift | 56.93s (EDL says 56.84s) — within tolerance |
| Voice mean | −22 to −10 dB | **−20.5 dB** |
| Voice peak | ≤ −0.5 dB | **−4.3 dB** |
| Seam (truly-black columns) | < 85% of strip | 25–71% (content varies; well below) |
| Seam variance | > 8 (real content has texture) | 71–117 |
