"""EDL → ffmpeg build.sh emitter.

Reads a validated EDL JSON and the chosen format profile, emits a concrete build.sh in
the working directory that ffmpeg can run. Honors all format-profile defaults
(crop-to-fill, LUFS targets, sidechain ducking, cut style, caption style).

Source patterns inherited from the reel-editor migration live in
``scripts/build.sh.template`` — the composer either generates a fresh build.sh from the
EDL or fills the template for the reel format.

Filter graph patterns (key ones, full reference in scripts/build.sh.template):

Per-segment crop-to-fill:
    [N:v]trim=<start>:<end>,setpts=PTS-STARTPTS,
         scale=-2:<H>:flags=lanczos,
         crop=<W>:<H>,
         setsar=1,format=yuv420p[seg_K];

Concat:
    [seg_1][seg_2]...[seg_N]concat=n=N:v=1:a=0[track];

Audio (voice + music):
    [0:a]highpass=f=80,loudnorm=I=<target>:LRA=11:TP=-1.5[voice];
    [voice]asplit=2[voice_sc][voice_mix];
    [M:a]atrim=start=<music_start>,asetpts=PTS-STARTPTS,
         loudnorm=I=-26:LRA=11:TP=-3[music_norm];
    [music_norm][voice_sc]sidechaincompress=threshold=0.04:ratio=10:attack=10:release=400
                          [music_ducked];
    [voice_mix][music_ducked]amix=inputs=2:duration=first:normalize=0[amix];
    [amix]afade=t=in:st=0:d=0.3,afade=t=out:st=<fade_out>:d=1.0[aout]

30ms fade at every cut: applied as per-segment afade in/out of 0.030s on audio chunks
before concat — never silent pop.

Captions burn: [stacked_fade]ass=<captions.ass>[vout]

Usage:
    uv run python helpers/compose.py build work/edl.json --format reel --out build.sh
    bash build.sh                          # produces edit/final.mp4

PHASE: P2 (reel format), P3 (all other format profiles)
"""
import argparse
import sys
from pathlib import Path


def build(edl_path: Path, format_name: str, out: Path) -> Path:
    """Emit a build.sh that renders the EDL. Returns ``out``.

    TODO(P2):
    - Load EDL
    - Load formats/<name>.md defaults
    - For each video segment: emit trim+scale+crop+setsar+format
    - For each annotation: emit overlay filter snippet (from helpers/annotations.py)
    - For audio: emit voice+music chain w/ sidechain
    - For captions: emit ass= filter
    - For 30ms fades: emit per-segment afade chain
    - Write build.sh w/ ffmpeg invocation
    """
    raise NotImplementedError("P2 — implement EDL → build.sh emitter")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("edl", type=Path)
    ap.add_argument("--format", required=True)
    ap.add_argument("--out", type=Path, default=Path("build.sh"))
    args = ap.parse_args()
    out = build(args.edl, args.format, args.out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
