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
  command -v asciinema >/dev/null || { echo "install asciinema first"; exit 1; }
  CAST="${OUT%.mp4}.cast"
  asciinema rec -t "$DUR" "$CAST"
  # TODO(P3): convert .cast → svg → mp4 via svg-term-cli + ffmpeg
  echo "wrote $CAST (mp4 conversion TODO)"
else
  # Reuse the desktop recorder for full-display capture; cropping to the terminal happens
  # in post via ffmpeg crop filter (the EDL annotates the rect).
  exec "$(dirname "$0")/record_desktop.sh" "$OUT" "$DUR"
fi
