# project.md — session memory

`project.md` lives in the working directory of every edit job. It persists choices across
sessions so you can resume an edit a week later without re-deciding everything.

This file is an **example** showing the canonical shape. The agent writes a real one to
`<your-footage-dir>/project.md` automatically.

```markdown
# Project — sentinel-launch-reel

Created: 2026-05-19
Last touched: 2026-05-19

## Brief

90s explainer of Sentinel covering: external surface mapping, finding triage flow,
remediation export. Target: LinkedIn (1:1) + Instagram (9:16).

## Format

Primary: explainer (16:9)
Re-export: square (1:1), reel (9:16) at publish time

## Sources

- Footage: ./Movie\ on\ 12-05-26\ at\ 6.29\ PM\ \#2.mov  (talking head, 4m12s)
- Screen recordings: ./sentinel_reel/  (Playwright-captured, 8 clips)
- Script: ./script.md  (reviewed 2026-05-19)

## Style

- VO: OpenAI TTS, voice=nova  (re-record manually if user wants tighter delivery)
- Music: tracks/voltaic-driving.mp3 (CC-BY 4.0, ArtistX — attribution below)
- Color grade: neutral_punch on head, cool_clean on screen recordings
- Captions: explainer_karaoke profile, amber highlight
- Cursor: smoothed bezier, no trail

## Decisions (so they survive the session)

- Skipped a "team founded in 2024" line — felt like filler
- Cut the 3rd take of the export flow VO (slurred "remediation")
- Bumped music start from 0s → 8.0s to skip the soft intro

## Music attribution (must surface in publish caption)

Voltaic Drive by ArtistX — CC BY 4.0 — https://example.com/voltaic-drive
```

## What the agent writes here automatically

After key decisions, the agent appends one-liners:

- Format + duration + aspect choices
- Voice + music choices
- Source files used
- Notable cuts (filler removed, takes selected, lines skipped)
- Style overrides from chat
- CC-BY attribution strings
- Any caveats / known issues
