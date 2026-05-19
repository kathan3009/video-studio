# install.md — first-run setup

Read by the agent on first invocation. **Do these steps in order, then stop.** Don't
transcribe, edit, or do anything else until the user drops footage in a folder.

## 1. Symlink into agent's skills dir

Detect which agent is running, then symlink the repo into that agent's skills directory.

```bash
# Claude Code
ln -sfn "$(pwd)" ~/.claude/skills/video-studio

# Codex
# ln -sfn "$(pwd)" ~/.codex/skills/video-studio

# Hermes / Openclaw / others — check their docs for the skills dir path
```

The user can also bind it manually if their agent uses a different path. Don't fail if
the dir doesn't exist — just tell the user where the repo lives and let them symlink.

## 2. Install Python deps with uv

```bash
# Install uv if not present
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh

uv sync
```

`uv sync` reads `pyproject.toml` and creates `.venv/` with all Python deps:
`faster-whisper`, `whisperx`, `demucs`, `openai`, `pillow`, `librosa`, `manim`, plus
optional local-TTS engines (`piper-tts`, `kokoro-onnx`, `TTS`).

## 3. Install Node deps + Playwright browsers

```bash
npm install
npx playwright install chromium
```

## 4. Install system binaries

### macOS

```bash
brew install ffmpeg yt-dlp
# For libass subtitle burn-in, prefer ffmpeg-full:
brew install ffmpeg-full 2>/dev/null || true
# Confirm libass is available
ffmpeg -filters 2>/dev/null | grep -E '^ .. (ass|subtitles) ' || \
  echo "WARNING: ffmpeg lacks libass — captions won't burn. Install ffmpeg-full."
```

### Linux (Debian/Ubuntu)

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg yt-dlp libass-dev
```

## 5. Set up the OpenAI API key (for default TTS)

Voiceovers default to OpenAI TTS. Everything else (transcription, editing, rendering) is
100% local and free. Ask the user to paste their key:

```bash
cp .env.example .env
# Then prompt user: "Paste your OpenAI API key (or press enter to skip and use local Piper/Kokoro TTS)"
# Write OPENAI_API_KEY=... into .env
```

Grab a key at https://platform.openai.com/api-keys. If the user skips, fall back to
local Piper/Kokoro TTS — covered in `helpers/tts.py`.

## 6. Smoke test

```bash
# Confirm Whisper works on a 5s sample
uv run python -c "from faster_whisper import WhisperModel; print('whisper ok')"

# Confirm Playwright launches
node -e "require('playwright').chromium.launch().then(b => b.close()).then(() => console.log('playwright ok'))"

# Confirm ffmpeg has libass
ffmpeg -filters 2>/dev/null | grep -q ' ass ' && echo "ffmpeg+libass ok" || echo "ffmpeg MISSING libass"
```

## 7. Tell the user and stop

Report what was installed. Then **stop**. Don't start transcribing, don't probe the user's
folders for media. Wait until they drop footage into a directory and ask for an edit.

A good "ready" message:

```
video-studio is installed at ~/Developer/video-studio and symlinked into your agent.

OpenAI TTS: <ready | skipped, will use local Piper>
Whisper: ok
Playwright: ok
ffmpeg + libass: <ok | MISSING — captions won't burn>

Drop footage in any folder and say what you want — "edit these into a 60s reel", "make
a 90s explainer of <product>", "cut a podcast clip from this recording", etc.
```

## Manual install (if the user prefers to do it themselves)

```bash
git clone https://github.com/kathan3009/video-studio ~/Developer/video-studio
ln -sfn ~/Developer/video-studio ~/.claude/skills/video-studio
cd ~/Developer/video-studio
uv sync && npm install
brew install ffmpeg yt-dlp                  # macOS
npx playwright install chromium
cp .env.example .env && $EDITOR .env        # paste OPENAI_API_KEY
```
