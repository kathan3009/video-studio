#!/usr/bin/env bash
# Record a mobile device (iOS simulator or Android via scrcpy).
#
# iOS:     uses idb to capture a connected simulator (https://fbidb.io)
# Android: uses scrcpy with --record (https://github.com/Genymobile/scrcpy)
#
# Usage:
#   record_mobile.sh <out.mp4> <duration_seconds> [--ios | --android]
#
# PHASE: P3
set -euo pipefail

OUT="${1:?usage: record_mobile.sh <out.mp4> <duration>}"
DUR="${2:?missing duration}"
PLATFORM="${3:---ios}"

case "$PLATFORM" in
  --ios)
    command -v xcrun >/dev/null || { echo "Xcode command-line tools required for iOS sim recording"; exit 1; }
    # Prefer `xcrun simctl io booted recordVideo` (built into Xcode, no idb needed).
    BOOTED=$(xcrun simctl list devices booted | awk '/Booted/ {print $NF; exit}' | tr -d '()')
    [[ -n "$BOOTED" ]] || { echo "No booted iOS simulator. Boot one in Simulator.app first."; exit 1; }
    echo "Recording iOS simulator ${BOOTED} for ${DUR}s → $OUT"
    # recordVideo blocks; we send SIGINT after DUR seconds to stop cleanly.
    xcrun simctl io booted recordVideo --codec h264 --force "$OUT" &
    REC_PID=$!
    sleep "$DUR"
    kill -INT $REC_PID
    wait $REC_PID 2>/dev/null || true
    echo "wrote $OUT" ;;
  --android)
    command -v scrcpy >/dev/null || { echo "install scrcpy first: brew install scrcpy"; exit 1; }
    timeout "$DUR" scrcpy --record="$OUT" --no-display || true
    echo "wrote $OUT" ;;
  *) echo "unknown platform $PLATFORM" >&2; exit 1 ;;
esac
