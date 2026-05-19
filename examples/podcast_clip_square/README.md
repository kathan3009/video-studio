# Example: Podcast clip (1:1 square)

30-second single-speaker clip in the `podcast_clip` format, rendered at 1:1 (1080×1080)
for LinkedIn / Twitter / Instagram feed posts.

## Files

```
podcast_clip_square/
├── README.md
├── edl.json       # single-track, 3 segments with grade escalation
└── final.mp4      # 30s, 1080×1080 (10 MB)
```

## What this exercises

- Single-track (non-split-screen) composer path — same EDL schema, no vstack
- `podcast_2word_pop` caption profile — 2-word UPPERCASE chunks, pop-in animation, lower-third
- Color grade transitions across 3 segments: `neutral_punch` → `warm_cinematic` → `neutral_punch`
- 1:1 aspect rendering (different from reel's 9:16 and explainer's 16:9)

## Self-eval result

PASS. 1080×1080, h264/AAC, 30.0s on the dot, audio mean −20.3 dB, peak −4.4 dB.

## Adapting for a real multi-speaker podcast

This example uses a single-speaker source as a stand-in. For a real two-speaker podcast:

1. Run `transcribe.py` with `--diarize` (requires `uv pip install '.[diarize]'` — WhisperX)
2. The transcript will have speaker labels (S0, S1, …)
3. In `caption_style.py build`, pass `--speakers S0=#FFD60A,S1=#00C2FF` to color-code captions per speaker
4. Use `vstack`-style multi-track EDL (one panel per speaker)
