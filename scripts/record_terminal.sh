#!/usr/bin/env bash
# Record a terminal session for tutorial / explainer videos.
#
# Two modes:
#   --asciinema   uses asciinema (smaller files, replayable as svg-cast → video)
#   --screen      uses ffmpeg avfoundation/x11grab on the terminal window only
#
# Default: --screen (works without asciinema installed)
#
# Usage:
#   record_terminal.sh <out.mp4> <duration_seconds> [--asciinema] [--screen]
#
# PHASE: P3
set -euo pipefail

OUT="${1:?usage: record_terminal.sh <out.mp4> <duration>}"
DUR="${2:?missing duration}"
MODE="screen"
shift 2 || true
while [[ $# -gt 0 ]]; do
  case "$1" in
    --asciinema) MODE="asciinema"; shift ;;
    --screen)    MODE="screen";    shift ;;
    *) echo "unknown arg $1" >&2; exit 1 ;;
  esac
done

if [[ "$MODE" == "asciinema" ]]; then
  command -v asciinema >/dev/null || { echo "install asciinema first (brew install asciinema)"; exit 1; }
  command -v agg >/dev/null || { echo "install agg (asciinema gif generator): brew install agg"; exit 1; }
  CAST="${OUT%.mp4}.cast"
  GIF="${OUT%.mp4}.gif"
  echo "Recording terminal session for ${DUR}s. Type your commands, then exit when done."
  asciinema rec -t "$DUR" "$CAST"
  # Convert .cast → .gif via agg, then .gif → .mp4 via ffmpeg
  agg --font-size 28 --theme monokai "$CAST" "$GIF"
  FFMPEG="${FFMPEG:-/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg}"
  [[ -x "$FFMPEG" ]] || FFMPEG="ffmpeg"
  "$FFMPEG" -y -v error -i "$GIF" -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -movflags +faststart "$OUT"
  echo "wrote $OUT (also kept $CAST and $GIF)"
else
  # Reuse the desktop recorder for full-display capture; cropping to the terminal happens
  # in post via ffmpeg crop filter (the EDL annotates the rect).
  exec "$(dirname "$0")/record_desktop.sh" "$OUT" "$DUR"
fi
