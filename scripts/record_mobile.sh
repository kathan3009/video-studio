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
    command -v idb >/dev/null || { echo "install idb first: brew tap facebook/fb && brew install idb-companion"; exit 1; }
    # TODO(P3): use idb video record + timeout
    echo "TODO(P3): iOS recording via idb"; exit 2 ;;
  --android)
    command -v scrcpy >/dev/null || { echo "install scrcpy first: brew install scrcpy"; exit 1; }
    timeout "$DUR" scrcpy --record="$OUT" --no-display || true
    echo "wrote $OUT" ;;
  *) echo "unknown platform $PLATFORM" >&2; exit 1 ;;
esac
