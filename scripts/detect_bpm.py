#!/usr/bin/env python3
"""Detect BPM and beat times in an audio track for visual-cut alignment.

Tries librosa first (best results); falls back to a simple onset-based estimator using
ffmpeg's astats if librosa isn't installed.

Output: first line = `BPM: <float>`. Subsequent lines = one beat timestamp per line, in
seconds, relative to the *track start* (not the reel timeline — subtract music_start
offset when comparing).

Usage:  detect_bpm.py <audio.mp3> [--max-beats 200]
        # Install librosa for best results:  uv tool install librosa  (or pip install librosa)
"""
import sys
import argparse
import subprocess
import shutil


def via_librosa(path):
    try:
        import librosa
    except ImportError:
        return None
    y, sr = librosa.load(path, sr=22050, mono=True)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units='time')
    bpm = float(tempo) if hasattr(tempo, '__float__') else float(tempo[0])
    return bpm, [float(t) for t in beats]


def via_ffmpeg_onsets(path):
    """Crude fallback: detect onsets via short-time energy + pick local peaks.
    Adequate for picking visual cut points but won't give a clean BPM."""
    ffmpeg = shutil.which('ffmpeg') or '/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg'
    # Decode to 22050 mono raw PCM
    cmd = [ffmpeg, '-v', 'error', '-i', path, '-ac', '1', '-ar', '22050', '-f', 's16le', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    import array
    samples = array.array('h')
    samples.frombytes(raw)
    sr = 22050
    win = sr // 20  # 50 ms windows
    rms = []
    for i in range(0, len(samples) - win, win):
        s = 0
        for v in samples[i:i + win]:
            s += v * v
        rms.append((s / win) ** 0.5)
    # Local peak picking
    onsets = []
    for i in range(2, len(rms) - 2):
        if rms[i] > rms[i - 1] and rms[i] > rms[i + 1] and rms[i] > 1500:
            # Require it to be a meaningful jump
            base = (rms[i - 2] + rms[i - 1]) / 2 + 1
            if rms[i] / base > 1.4:
                onsets.append(i * win / sr)
    # Estimate BPM from median onset spacing
    if len(onsets) > 4:
        diffs = sorted(onsets[i + 1] - onsets[i] for i in range(len(onsets) - 1))
        med = diffs[len(diffs) // 2]
        bpm = 60.0 / med if med > 0 else 0.0
    else:
        bpm = 0.0
    return bpm, onsets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('audio')
    ap.add_argument('--max-beats', type=int, default=500)
    args = ap.parse_args()

    result = via_librosa(args.audio)
    method = 'librosa'
    if result is None:
        result = via_ffmpeg_onsets(args.audio)
        method = 'ffmpeg-onsets (fallback)'

    bpm, beats = result
    print(f"# method: {method}")
    print(f"BPM: {bpm:.2f}")
    for t in beats[:args.max_beats]:
        print(f"{t:.3f}")


if __name__ == '__main__':
    main()
