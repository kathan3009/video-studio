<p align="center">
  <img src="static/video-studio-banner.png" alt="video-studio" width="100%">
</p>

# video-studio

Open-source video pipeline for Claude Code. Free and local by default. Write scripts,
voice them, record product screens with Playwright, transcribe with Whisper, plan cuts
with word-level precision, render with ffmpeg, self-evaluate, publish.

One repo. One skill. Many formats — reel, podcast clip, tutorial, explainer, square.

## What it does

- **Writes scripts** with beat-budgets per format — review and edit before recording
- **Records voiceovers** via OpenAI TTS (default) or Piper / Kokoro / Coqui XTTS (free, local)
- **Records product screens** via Playwright — handles login, danger-button avoidance, element-aware capture
- **Records terminal / desktop / mobile** via ffmpeg avfoundation, asciinema, scrcpy/idb
- **Transcribes locally** with `faster-whisper` + `WhisperX` for word-level + diarization (free)
- **Refines transcripts** — fixes brand names, domains, jargon before captions burn
- **Cuts filler words** (`umm`, `uh`, false starts) and dead space between takes
- **Picks the best take** when you do multiple
- **Auto color grades** per segment (warm cinematic, neutral punch, custom ffmpeg chains)
- **30ms audio fades** at every cut so you never hear a pop
- **Burns styled captions** — 3-word reel chunks, 2-word podcast chunks, lower-third tutorial bars, karaoke word-highlight, speaker-color for podcasts
- **Adds annotations** to screen recordings — highlights, arrows, numbered step badges, smoothed cursor paths
- **Smart zoom** — element-aware on Playwright captures, saliency-based for desktop/terminal
- **Auto-pacing** — VO-locked freeze-fill or speed-ramps to keep narration on-beat
- **Generates animation overlays** via Manim, Remotion, or PIL — parallel sub-agents, one per overlay
- **Self-evaluates** at every cut boundary before showing you anything (max 3 fix loops)
- **Persists session memory** in `project.md`
- **Publishes bundle** — multi-aspect masters, per-platform captions, thumbnails, CC-BY attribution

## Setup prompt

Paste into Claude Code, Codex, Hermes, or any agent with shell access:

```text
Set up https://github.com/kathan3009/video-studio for me.

Read install.md first to install this repo, wire up ffmpeg + yt-dlp,
register the skill with whichever agent you're running under, and set
up the OpenAI API key — ask me to paste it when you need it. Then read
SKILL.md for daily usage, and always read helpers/ because that's where
the editing scripts live. After install, don't transcribe anything on
your own — just tell me it's ready and wait for me to drop footage into
a folder.
```

Then point your agent at a folder:

```bash
cd /path/to/your/footage
claude
```

And in the session:

> edit these into a 60s reel
> make a 90s explainer of <product> covering <topics>
> cut a podcast clip from this recording, find the best 60s
> write me a 90s script about <topic>, then voice it

## Manual install

```bash
git clone https://github.com/kathan3009/video-studio ~/Developer/video-studio
ln -sfn ~/Developer/video-studio ~/.claude/skills/video-studio
cd ~/Developer/video-studio
uv sync && npm install
brew install ffmpeg yt-dlp                  # macOS
npx playwright install chromium
cp .env.example .env && $EDITOR .env        # paste OPENAI_API_KEY (optional)
```

## How it works

Same core idea as [browser-use/video-use](https://github.com/browser-use/video-use): the
LLM never watches the video, it **reads** it. Word-level Whisper transcript + on-demand
filmstrip+waveform PNG (`helpers/timeline_view.py`) at decision points. No frame-dumping.

What video-studio adds on top:

| | video-use | video-studio |
|---|---|---|
| Transcription | ElevenLabs Scribe (paid) | faster-whisper + WhisperX (free, local) |
| Voiceover | not handled | OpenAI TTS default; Piper/Kokoro/Coqui free fallbacks |
| Script writing | not handled | per-format teleprompter generators |
| Screen recording | not handled | Playwright + desktop + terminal + mobile |
| Format coverage | general (one mode) | reel / podcast-clip / tutorial / explainer / square |
| Caption refinement | passes-through | mandatory brand-name / domain / jargon fix |
| Annotations | not handled | highlights, arrows, badges, cursor smoothing, smart zoom |

Same architecture though: text-first reasoning, on-demand visuals, ask→confirm→execute→
self-eval→persist, project.md session memory.

## Repo layout

```
video-studio/
├── README.md, install.md, SKILL.md          # top-level
├── helpers/                                  # Python brain — agent always reads
├── scripts/                                  # Node/shell capture
├── formats/                                  # one .md per format profile
├── templates/                                # script teleprompters + plan schemas
└── examples/                                 # worked examples
```

See `SKILL.md` for daily usage, `formats/<name>.md` for per-format rules.

## License

MIT © Kathan Desai
