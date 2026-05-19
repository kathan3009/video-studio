"""Render a Remotion component for kinetic typography / UI animation overlays.

Spec format:

    {
      "id": "ov1",
      "duration": 4.0,
      "size": [1080, 720],
      "kind": "remotion",
      "template": "kinetic_text",        # or "lower_third", "logo_reveal", "progress_bar"
      "data": {
        "text": "99.9% UPTIME",
        "subtitle": "since the last quarter",
        "color": "#ffffff",
        "background": "transparent"
      },
      "fps": 30
    }

Templates:
    kinetic_text   — large text with word-by-word reveal + scale-pop per word
    lower_third    — name+title slide-in card
    logo_reveal    — logo scale+rotate in
    progress_bar   — animated bar from 0% to target

Output: WebM with alpha (VP9 + alpha) at work/overlays/<id>.webm.

This runner bootstraps a Remotion project on first use (one-time, into ~/.video-studio/remotion-root/),
then renders the requested composition. Subsequent runs reuse the project — fast.

Requires `node` (≥20) and `npx`. Remotion itself is auto-installed on first run.

Usage:
    uv run python helpers/animation/remotion_runner.py spec.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


REMOTION_ROOT = Path.home() / ".video-studio" / "remotion-root"


PACKAGE_JSON = """{
  "name": "video-studio-remotion",
  "version": "1.0.0",
  "scripts": { "render": "remotion render" },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "remotion": "^4.0.0",
    "@remotion/cli": "^4.0.0",
    "@remotion/bundler": "^4.0.0"
  }
}
"""

INDEX_TSX = """import { registerRoot, Composition } from "remotion";
import { KineticText } from "./KineticText";
import { LowerThird } from "./LowerThird";
import { LogoReveal } from "./LogoReveal";
import { ProgressBar } from "./ProgressBar";

const Root: React.FC = () => (
  <>
    <Composition id="kinetic_text" component={KineticText as any}
      durationInFrames={120} fps={30} width={1080} height={720}
      defaultProps={{ text: "KINETIC", subtitle: "", color: "#fff" }} />
    <Composition id="lower_third" component={LowerThird as any}
      durationInFrames={120} fps={30} width={1080} height={220}
      defaultProps={{ name: "Name", title: "Title" }} />
    <Composition id="logo_reveal" component={LogoReveal as any}
      durationInFrames={90} fps={30} width={1080} height={720}
      defaultProps={{ text: "BRAND" }} />
    <Composition id="progress_bar" component={ProgressBar as any}
      durationInFrames={120} fps={30} width={1080} height={120}
      defaultProps={{ label: "Loading", target: 100 }} />
  </>
);
registerRoot(Root);
"""

KINETIC_TSX = """import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, spring } from "remotion";
export const KineticText: React.FC<{text: string, subtitle: string, color: string}> = ({ text, subtitle, color }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = text.split(" ");
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "column" }}>
      <div style={{ fontSize: 120, fontWeight: 900, fontFamily: "Helvetica", color, textAlign: "center" }}>
        {words.map((w, i) => {
          const start = i * 8;
          const s = spring({ frame: f - start, fps, config: { damping: 12, stiffness: 200 }});
          const opacity = interpolate(s, [0, 1], [0, 1]);
          const scale = interpolate(s, [0, 1], [0.4, 1]);
          return <span key={i} style={{ display: "inline-block", margin: "0 12px", opacity, transform: `scale(${scale})` }}>{w}</span>;
        })}
      </div>
      {subtitle ? <div style={{ marginTop: 24, fontSize: 36, opacity: interpolate(f, [20, 40], [0, 1]), color }}>{subtitle}</div> : null}
    </AbsoluteFill>
  );
};
"""

LOWER_TSX = """import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, spring } from "remotion";
export const LowerThird: React.FC<{name: string, title: string}> = ({ name, title }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f, fps, config: { damping: 14 }});
  const x = interpolate(s, [0, 1], [-600, 0]);
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: 60, bottom: 30, transform: `translateX(${x}px)`,
        background: "rgba(0,0,0,0.78)", borderRadius: 12, padding: "18px 32px", color: "#fff",
        fontFamily: "Helvetica" }}>
        <div style={{ fontSize: 64, fontWeight: 800 }}>{name}</div>
        <div style={{ fontSize: 32, opacity: 0.85 }}>{title}</div>
      </div>
    </AbsoluteFill>
  );
};
"""

LOGO_TSX = """import { AbsoluteFill, useCurrentFrame, useVideoConfig, spring } from "remotion";
export const LogoReveal: React.FC<{text: string}> = ({ text }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f, fps, config: { damping: 8, stiffness: 120 }});
  const scale = s;
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
      <div style={{ fontSize: 200, fontWeight: 900, color: "#fff", fontFamily: "Helvetica", transform: `scale(${scale})` }}>{text}</div>
    </AbsoluteFill>
  );
};
"""

PROGRESS_TSX = """import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
export const ProgressBar: React.FC<{label: string, target: number}> = ({ label, target }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const p = interpolate(f, [0, durationInFrames - 1], [0, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ flexDirection: "column", justifyContent: "center", alignItems: "center", padding: 24 }}>
      <div style={{ color: "#fff", fontSize: 36, fontFamily: "Helvetica", marginBottom: 10 }}>{label}: {(target * p).toFixed(0)}%</div>
      <div style={{ width: "80%", height: 24, background: "rgba(255,255,255,0.2)", borderRadius: 12, overflow: "hidden" }}>
        <div style={{ width: `${p * 100}%`, height: "100%", background: "#0AD6FF" }} />
      </div>
    </AbsoluteFill>
  );
};
"""


def _bootstrap_project() -> Path:
    if (REMOTION_ROOT / "node_modules").exists():
        return REMOTION_ROOT
    REMOTION_ROOT.mkdir(parents=True, exist_ok=True)
    (REMOTION_ROOT / "package.json").write_text(PACKAGE_JSON)
    src = REMOTION_ROOT / "src"
    src.mkdir(exist_ok=True)
    (src / "index.tsx").write_text(INDEX_TSX)
    (src / "KineticText.tsx").write_text(KINETIC_TSX)
    (src / "LowerThird.tsx").write_text(LOWER_TSX)
    (src / "LogoReveal.tsx").write_text(LOGO_TSX)
    (src / "ProgressBar.tsx").write_text(PROGRESS_TSX)
    # remotion.config.ts
    (REMOTION_ROOT / "remotion.config.ts").write_text(
        'import { Config } from "@remotion/cli/config";\nConfig.setVideoImageFormat("png");\n'
    )
    subprocess.run(["npm", "install", "--silent"], cwd=REMOTION_ROOT, check=True)
    return REMOTION_ROOT


def render(spec: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    aid = spec.get("id", "anim")
    if shutil.which("npx") is None or shutil.which("node") is None:
        raise RuntimeError("node + npx required for Remotion. Install Node 20+.")

    root = _bootstrap_project()
    composition = spec.get("template", "kinetic_text")
    fps = int(spec.get("fps", 30))
    dur_frames = int(round(float(spec["duration"]) * fps))
    w, h = spec.get("size", [1080, 720])
    out = out_dir / f"{aid}.webm"
    props_json = json.dumps(spec.get("data", {}))

    cmd = [
        "npx", "remotion", "render",
        "src/index.tsx", composition, str(out),
        "--codec", "vp9",
        "--width", str(w), "--height", str(h),
        "--frames", f"0-{dur_frames - 1}",
        "--props", props_json,
        "--quiet",
    ]
    subprocess.run(cmd, cwd=root, check=True)
    print(f"[remotion_runner] wrote {out}", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("work/overlays"))
    args = ap.parse_args()
    out = render(json.loads(args.spec.read_text()), args.out_dir)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
