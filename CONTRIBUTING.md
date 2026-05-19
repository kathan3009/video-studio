# Contributing to video-studio

Thanks for wanting to help. This doc has the few rules + conventions to follow.

## Quick start

```bash
git clone https://github.com/kathan3009/video-studio
cd video-studio
uv sync --extra dev
npm install
npx playwright install chromium
```

Run the smoke check:

```bash
uv run python -c "from helpers import transcribe, compose, self_eval; print('ok')"
```

## Project layout

```
helpers/      Python brain — every editing/render decision lives here
scripts/      Node + shell capture (Playwright, ffmpeg avfoundation, asciinema, scrcpy)
formats/      One Markdown file per output format profile (reel, podcast_clip, ...)
templates/    Teleprompter scripts + JSON plan schemas + project.md template
examples/     Worked examples — read these to learn the patterns
static/       Repo art and reference visuals
```

## Architectural rules (the load-bearing ones)

1. **Text is the surface, frames are on demand.** Never frame-dump a video into the LLM
   context. The transcript (`takes_packed.md`) is what the LLM reasons over. Visual
   verification goes through `helpers/timeline_view.py` → one PNG per decision point.

2. **Free, local, offline by default.** Every helper must work without a paid API. If a
   feature needs a paid API (OpenAI TTS, ElevenLabs), it's a *fallback path*; the free
   path must exist. Heavy ML deps (`demucs`, `whisperx`, `TTS`) live in
   `pyproject.toml`'s `[project.optional-dependencies]` so the core install is light.

3. **Format profiles own their rules.** `formats/<name>.md` is the authoritative source
   for output spec, layout, caption style, audio targets. Don't hard-code these in
   `helpers/compose.py` — read them from the profile and the EDL.

4. **Crop-to-fill, never letterbox.** Unless the user explicitly asks for letterboxing,
   every video segment gets `scale=-2:H` followed by `crop=W:H` so panels meet cleanly.
   No black bars between split-screen panels.

5. **Self-eval has to pass before you say done.** If `self_eval.py` flags issues, the
   composer should adjust and re-render (max 3 attempts), then report failures
   explicitly. Never claim success on a video the eval rejected.

6. **Brand-name SRT refinement is mandatory.** Captions are *only* burned from a
   refined SRT, never from the raw Whisper output. The refinement step (`refine_srt.py`)
   is part of the canonical pipeline — don't skip it.

## Style

- **Python**: `ruff` for lint, line length 100, `from __future__ import annotations`
  in every module. Type hints required on public functions.
- **Bash**: `set -euo pipefail` at the top of every script. `shellcheck`-clean.
- **JavaScript**: 2-space indent, no semicolons style is fine, but be consistent within
  a file.

## Tests

There's no full test harness yet — that's the next contribution opportunity. Right now
testing is "render a known-good source and inspect the output." If you add a feature:

1. Add a worked example under `examples/<feature>/` with a real source + EDL + expected
   frame
2. Document the example in the example's README

## Pull request checklist

- [ ] Lint clean (`uv run ruff check helpers/`)
- [ ] Each new helper has a one-line summary at the top of its docstring + a `Usage:`
  block
- [ ] Each new format profile under `formats/` includes layout math + audio targets +
  verification checklist
- [ ] If you touched the EDL schema, update `helpers/edl_planner.py` validator + the
  example EDL in its docstring
- [ ] If you touched `helpers/compose.py`, render a sample reel end-to-end to confirm
  the filter graph still composes (use `examples/sentinel_reel/` if you have nothing
  else)

## Filing issues

Include:

- macOS or Linux + distro
- `ffmpeg -version` output (specifically: does it include `libass`?)
- `uv pip list` output for the helpers you used
- A minimal repro: the input file(s) + the EDL JSON + the build.sh that was emitted
- The actual error from ffmpeg's stderr (not just "ffmpeg failed")

## What's wanted

- More format profiles (`square_story`, `cinemagraph`, `loop`?)
- Vision-pick thumbnail using a free local model
- Real WhisperX podcast diarization profile worked example
- Linux compatibility audit (most paths are macOS-first today)
- Translation pipeline for multilingual caption burns
