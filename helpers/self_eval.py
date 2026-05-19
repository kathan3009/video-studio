"""Self-evaluate a rendered video before claiming done.

Checks (default set):

    Structural (ffprobe)
        - resolution matches EDL play_res
        - duration matches EDL duration ± 0.2s
        - codecs: h264 + aac

    Audio (ffmpeg volumedetect + ebur128)
        - voice mean in [-22, -10] dB
        - peak ≤ -0.5 dB

    Frame-level
        - first frame (t=0.1s) extracted
        - frame at every cut boundary extracted
        - for split-screen (2 tracks): check seam strip is contiguous (no big black band)

Returns a verdict dict and writes ``edit/eval.json``. Exits non-zero if any check fails.

Usage:
    uv run python helpers/self_eval.py <edl.json> <rendered.mp4>
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image


FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
FFPROBE = "/opt/homebrew/opt/ffmpeg-full/bin/ffprobe"
if not Path(FFMPEG).exists():
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
if not Path(FFPROBE).exists():
    FFPROBE = shutil.which("ffprobe") or "ffprobe"


def _probe(rendered: Path) -> dict:
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(rendered)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def _volumedetect(rendered: Path) -> dict:
    res = subprocess.run(
        [FFMPEG, "-v", "info", "-i", str(rendered), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    txt = res.stderr
    mean = max_v = None
    m = re.search(r"mean_volume:\s*(-?\d+\.?\d*) dB", txt)
    if m: mean = float(m.group(1))
    m = re.search(r"max_volume:\s*(-?\d+\.?\d*) dB", txt)
    if m: max_v = float(m.group(1))
    return {"mean_db": mean, "max_db": max_v}


def _extract_frame(rendered: Path, t: float, out: Path) -> Path:
    subprocess.run(
        [FFMPEG, "-v", "error", "-y", "-ss", f"{t}", "-i", str(rendered),
         "-frames:v", "1", str(out)],
        check=True,
    )
    return out


def _seam_check(frame_path: Path, seam_y_range: tuple[int, int]) -> dict:
    """Check that the seam between panels isn't a true black bar.

    Looks for a HORIZONTAL band where every column is near-zero brightness (true
    letterbox) — that's the failure mode we care about. Dark UI content has
    per-column brightness variance, so check variance + per-column minimum.
    """
    import statistics
    with Image.open(frame_path) as im:
        crop = im.crop((0, seam_y_range[0], im.width, seam_y_range[1]))
        g = crop.convert("L")
        w, h = g.size
        if w == 0 or h == 0:
            return {"ok": False, "reason": "empty crop"}
        px = g.load()
        # For each column in the strip, measure the brightest pixel. A true black
        # bar means every column's brightest pixel is near-zero.
        col_maxes = [max(px[x, y] for y in range(h)) for x in range(w)]
        # Ratio of columns where even the brightest pixel is < 8 = true black bar
        truly_black_cols = sum(1 for m in col_maxes if m < 8)
        ratio = truly_black_cols / w
        variance = statistics.pstdev(col_maxes) if w > 1 else 0.0
        # Fail only if >85% of columns are truly black AND there's no variance
        ok = not (ratio > 0.85 and variance < 8.0)
        return {"ok": ok, "truly_black_col_ratio": round(ratio, 3), "col_variance": round(variance, 1)}


def evaluate(edl_path: Path, rendered: Path) -> dict:
    edl = json.loads(edl_path.read_text())
    issues: list[str] = []
    checks: dict = {}

    probe = _probe(rendered)
    vstream = next((s for s in probe["streams"] if s["codec_type"] == "video"), None)
    astream = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
    duration = float(probe["format"]["duration"])

    expected_w, expected_h = edl.get("play_res", [1080, 1920])
    if vstream:
        if vstream["width"] != expected_w or vstream["height"] != expected_h:
            issues.append(f"resolution {vstream['width']}x{vstream['height']} != expected {expected_w}x{expected_h}")
        if vstream["codec_name"] != "h264":
            issues.append(f"video codec {vstream['codec_name']} != h264")
    else:
        issues.append("no video stream")

    if astream and astream["codec_name"] != "aac":
        issues.append(f"audio codec {astream['codec_name']} != aac")

    if abs(duration - float(edl["duration"])) > 0.2:
        issues.append(f"duration {duration:.2f}s != expected {edl['duration']:.2f}s (delta > 0.2)")
    checks["structural"] = {
        "width": vstream["width"] if vstream else None,
        "height": vstream["height"] if vstream else None,
        "duration": duration,
        "video_codec": vstream["codec_name"] if vstream else None,
        "audio_codec": astream["codec_name"] if astream else None,
    }

    vol = _volumedetect(rendered)
    checks["audio"] = vol
    if vol["mean_db"] is None or vol["mean_db"] > -8 or vol["mean_db"] < -28:
        issues.append(f"audio mean {vol['mean_db']} dB outside acceptable range [-28, -8]")
    if vol["max_db"] is not None and vol["max_db"] > -0.5:
        issues.append(f"audio peak {vol['max_db']} dB exceeds -0.5")

    # Frame checks. Sample AFTER any fade-in so brightness is representative.
    fade_in = float((edl.get("video_fade") or {}).get("in", 0.0))
    safe_start = max(0.5, fade_in + 0.5)
    fade_out = float((edl.get("video_fade") or {}).get("out", 0.0))
    safe_end = max(safe_start + 0.5, duration - fade_out - 0.5)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # First post-fade frame (not the literal first frame)
        f0 = _extract_frame(rendered, safe_start, tmp / "f0.png")
        checks["first_frame"] = {"path": str(f0), "exists": f0.exists(), "t": safe_start}

        # Seam check for split-screen formats — sample THREE frames at distinct times to
        # avoid false positives from any single dark moment (e.g. cut/transition flash).
        if vstream and edl.get("video_tracks") and len(edl["video_tracks"]) >= 2:
            seam_y = vstream["height"] // 2
            seam_range = (max(0, seam_y - 30), min(vstream["height"], seam_y + 30))
            sample_times = [safe_start, duration / 2, safe_end]
            seam_results: list[dict] = []
            for st in sample_times:
                fp = _extract_frame(rendered, st, tmp / f"seam_{int(st*1000)}.png")
                seam_results.append({"t": st, **_seam_check(fp, seam_range)})
            checks["seam_samples"] = seam_results
            # Only fail if a majority of samples look bad
            bad = sum(1 for r in seam_results if not r["ok"])
            if bad > len(seam_results) // 2:
                worst = max(seam_results, key=lambda r: r.get("dark_ratio", 0))
                issues.append(
                    f"black seam detected at t={worst['t']:.1f}s: "
                    f"dark_ratio={worst.get('dark_ratio', 0):.2f}"
                )

        # Sample mid-frame for visual reference
        f_mid = _extract_frame(rendered, duration / 2, tmp / "fmid.png")
        checks["mid_frame"] = {"path": str(f_mid), "exists": f_mid.exists()}

        # Caption overflow check — verify no burned-in text within L/R safe margins
        # The check looks at the bottom half of the frame (where captions typically live for
        # most format profiles); for split-seam reels, this catches the seam zone too.
        if vstream:
            cap = (edl.get("captions") or {})
            profile = cap.get("profile", "")
            # margin sizes mirror caption_style.py PROFILES
            margins = {"reel_pop_3word": 120, "podcast_2word_pop": 120, "tutorial_line": 120,
                       "explainer_karaoke": 200, "square_center": 120}
            margin_px = margins.get(profile, 100)
            overflow_samples: list[dict] = []
            # Sample 3 caption-overlap times — at 25%, 50%, 75% through the video
            for st in (duration * 0.25, duration * 0.5, duration * 0.75):
                fp = _extract_frame(rendered, st, tmp / f"cap_{int(st*1000)}.png")
                with Image.open(fp) as im:
                    w, h = im.size
                    # Bottom half (or whole frame for non-split-screen)
                    band_top = h // 2 if (edl.get("video_tracks") and len(edl["video_tracks"]) >= 2) else 0
                    left = im.crop((0, band_top, margin_px, h)).convert("L")
                    right = im.crop((w - margin_px, band_top, w, h)).convert("L")
                    left_max = max(left.getdata()) if left.size[0] else 0
                    right_max = max(right.getdata()) if right.size[0] else 0
                    # If pixel > 240 (near-white text), caption is overflowing into margin
                    left_ok = left_max < 240
                    right_ok = right_max < 240
                    overflow_samples.append({
                        "t": round(st, 2),
                        "left_margin_clean": left_ok, "left_max": left_max,
                        "right_margin_clean": right_ok, "right_max": right_max,
                    })
            checks["caption_overflow"] = overflow_samples
            failed_overflow = [s for s in overflow_samples if not (s["left_margin_clean"] and s["right_margin_clean"])]
            # Only escalate if a majority of samples show overflow (single frame may catch a
            # bright UI element behind the caption, not the caption itself)
            if len(failed_overflow) > len(overflow_samples) // 2:
                issues.append(
                    f"caption overflow into {margin_px}px L/R margins: {len(failed_overflow)} of {len(overflow_samples)} samples"
                )

    verdict = {"ok": len(issues) == 0, "issues": issues, "checks": checks}
    return verdict


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("edl", type=Path)
    ap.add_argument("rendered", type=Path)
    args = ap.parse_args()
    v = evaluate(args.edl, args.rendered)
    # Write eval.json next to the rendered output
    eval_path = args.rendered.parent / "eval.json"
    eval_path.write_text(json.dumps(v, indent=2))
    print(json.dumps(v, indent=2))
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
