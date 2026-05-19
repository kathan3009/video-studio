#!/usr/bin/env bash
# Record a desktop (non-browser) application via ffmpeg's native screen-capture.
#
# macOS:   uses avfoundation (built into ffmpeg)
# Linux:   uses x11grab
#
# Usage:
#   record_desktop.sh <out.mp4> <duration_seconds> [--region WxH+X+Y] [--display N]
#
# Defaults: capture primary display, full resolution, 30 fps.
#
# PHASE: P3
set -euo pipefail

OUT="${1:?usage: record_desktop.sh <out.mp4> <duration_seconds> [--region WxH+X+Y]}"
DUR="${2:?missing duration}"
shift 2

REGION=""
DISPLAY_IDX="1"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --region) REGION="$2"; shift 2 ;;
    --display) DISPLAY_IDX="$2"; shift 2 ;;
    *) echo "unknown arg $1" >&2; exit 1 ;;
  esac
done

FFMPEG="${FFMPEG:-/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg}"
[[ -x "$FFMPEG" ]] || FFMPEG="ffmpeg"

OS="$(uname -s)"
case "$OS" in
  Darwin)
    # macOS: avfoundation. List devices with:
    #   ffmpeg -f avfoundation -list_devices true -i ""
    # Screen indices are after camera indices; typically "1" or "2" for primary.
    INPUT_ARGS=( -f avfoundation -framerate 30 -capture_cursor 1 -i "${DISPLAY_IDX}:" )
    ;;
  Linux)
    DISPLAY_VAR="${DISPLAY:-:0.0}"
    INPUT_ARGS=( -f x11grab -framerate 30 -i "${DISPLAY_VAR}" )
    ;;
  *)
    echo "unsupported OS: $OS" >&2; exit 1 ;;
esac

# TODO(P3): implement --region cropping properly. For now, full display.
"$FFMPEG" -y "${INPUT_ARGS[@]}" -t "$DUR" -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p "$OUT"
echo "wrote $OUT"
