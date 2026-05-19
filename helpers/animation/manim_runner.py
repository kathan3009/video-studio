"""Render a Manim scene from a high-level animation spec.

Spec format:

    {
      "id": "ov1",
      "duration": 4.0,
      "size": [1080, 720],
      "kind": "manim",
      "spec": "plot of latency vs request count, two lines (before/after), labels",
      "scene_py": null    # optional: literal Manim Python; if omitted, a default
                          # scene is generated based on `template` (below)
      "template": "line_compare"   # line_compare | bar_grow | text_reveal | concept_diagram
      "data": { ... }     # template-specific knobs
    }

Templates:

    line_compare — two line plots; spec.data needs:
        {"x_label": "...", "y_label": "...",
         "before": [(x,y), ...], "after": [(x,y), ...],
         "before_label": "Before", "after_label": "After"}

    bar_grow — animated bar chart; data:
        {"bars": [("Label A", 30), ("Label B", 75), ...], "y_label": "..."}

    text_reveal — large kinetic text reveal; data:
        {"lines": ["Line 1", "Line 2", "Line 3"]}

    concept_diagram — three-node arrow flow; data:
        {"nodes": ["Input", "Process", "Output"], "arrows": [(0,1), (1,2)]}

Requires Manim community installed (``uv pip install '.[animate]'``).

Output: transparent .mov in ``work/overlays/<id>.mov``.

Usage:
    uv run python helpers/animation/manim_runner.py spec.json
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _scene_line_compare(data: dict) -> str:
    before = data.get("before", [(0, 0), (10, 50)])
    after = data.get("after", [(0, 0), (10, 10)])
    x_lab = data.get("x_label", "x")
    y_lab = data.get("y_label", "y")
    b_lab = data.get("before_label", "Before")
    a_lab = data.get("after_label", "After")
    max_x = max(p[0] for p in before + after) or 10
    max_y = max(p[1] for p in before + after) or 50

    return f"""
from manim import *

class S(Scene):
    def construct(self):
        self.camera.background_color = "#000000"
        ax = Axes(
            x_range=[0, {max_x * 1.05}, max(1, {max_x // 5})],
            y_range=[0, {max_y * 1.15}, max(1, {max_y // 5})],
            x_length=10, y_length=5,
            tips=False,
            axis_config={{"color": GREY_C}},
        )
        x_label = ax.get_x_axis_label(Text({x_lab!r}, font_size=24))
        y_label = ax.get_y_axis_label(Text({y_lab!r}, font_size=24))
        before_pts = {before}
        after_pts = {after}
        before_graph = VMobject(stroke_color=RED, stroke_width=4)
        before_graph.set_points_smoothly([ax.c2p(x, y) for x, y in before_pts])
        after_graph = VMobject(stroke_color=GREEN, stroke_width=4)
        after_graph.set_points_smoothly([ax.c2p(x, y) for x, y in after_pts])
        b_lab = Text({b_lab!r}, font_size=28, color=RED).next_to(before_graph, UP, buff=0.1)
        a_lab = Text({a_lab!r}, font_size=28, color=GREEN).next_to(after_graph, DOWN, buff=0.1)
        self.play(Create(ax), Write(x_label), Write(y_label), run_time=1.0)
        self.play(Create(before_graph), Write(b_lab), run_time=1.2)
        self.play(Create(after_graph), Write(a_lab), run_time=1.2)
        self.wait(0.6)
"""


def _scene_bar_grow(data: dict) -> str:
    bars = data.get("bars", [("A", 50), ("B", 75)])
    y_lab = data.get("y_label", "value")
    max_v = max(v for _, v in bars) or 100
    return f"""
from manim import *

class S(Scene):
    def construct(self):
        self.camera.background_color = "#000000"
        chart = BarChart(
            values=[v for _, v in {bars}],
            bar_names=[n for n, _ in {bars}],
            y_range=[0, {max_v * 1.15}, max(1, {max_v // 5})],
            y_length=5, x_length=8,
            bar_colors=[BLUE, GREEN, YELLOW, RED, PURPLE],
        )
        y_label = chart.get_y_axis_label(Text({y_lab!r}, font_size=24))
        self.play(Create(chart), Write(y_label), run_time=2.0)
        self.wait(1.0)
"""


def _scene_text_reveal(data: dict) -> str:
    lines = data.get("lines", ["One.", "Two.", "Three."])
    return f"""
from manim import *

class S(Scene):
    def construct(self):
        self.camera.background_color = "#000000"
        texts = [Text(l, font_size=72, color=WHITE) for l in {lines}]
        grp = VGroup(*texts).arrange(DOWN, buff=0.4)
        for t in texts:
            self.play(Write(t), run_time=0.7)
            self.wait(0.2)
        self.wait(0.4)
"""


def _scene_concept_diagram(data: dict) -> str:
    nodes = data.get("nodes", ["Input", "Process", "Output"])
    arrows = data.get("arrows", [(0, 1), (1, 2)])
    return f"""
from manim import *

class S(Scene):
    def construct(self):
        self.camera.background_color = "#000000"
        node_texts = [Text(n, font_size=32, color=WHITE) for n in {nodes}]
        boxes = [SurroundingRectangle(t, color=BLUE, buff=0.3) for t in node_texts]
        groups = [VGroup(b, t) for b, t in zip(boxes, node_texts)]
        for i, g in enumerate(groups):
            g.move_to([(i - len(groups)/2) * 4 + 2, 0, 0])
        arrows = []
        for src, dst in {arrows}:
            arrows.append(Arrow(groups[src].get_right(), groups[dst].get_left(), color=YELLOW, stroke_width=4))
        self.play(*[Create(g) for g in groups], run_time=1.2)
        self.play(*[Create(a) for a in arrows], run_time=1.0)
        self.wait(1.2)
"""


TEMPLATES = {
    "line_compare": _scene_line_compare,
    "bar_grow": _scene_bar_grow,
    "text_reveal": _scene_text_reveal,
    "concept_diagram": _scene_concept_diagram,
}


def render(spec: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    aid = spec.get("id", "anim")
    if shutil.which("manim") is None:
        raise RuntimeError("manim CLI not installed. Run: uv pip install '.[animate]'")

    scene_py = spec.get("scene_py")
    if not scene_py:
        template = spec.get("template", "text_reveal")
        if template not in TEMPLATES:
            raise ValueError(f"unknown template {template!r}; choose from {list(TEMPLATES)}")
        scene_py = TEMPLATES[template](spec.get("data", {}))

    w, h = spec.get("size", [1080, 720])

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        scene_file = tmp / "scene.py"
        scene_file.write_text(scene_py)
        media_dir = tmp / "media"
        cmd = [
            "manim", "render", str(scene_file), "S",
            "-o", aid,
            "--media_dir", str(media_dir),
            "--format", "mov",
            "-r", f"{w},{h}",
            "--transparent",
            "-q", "m",
            "--disable_caching",
        ]
        subprocess.run(cmd, check=True)
        produced = next(media_dir.rglob(f"{aid}.mov"), None)
        if not produced:
            raise RuntimeError("manim did not produce expected output")
        out = out_dir / f"{aid}.mov"
        shutil.copy2(produced, out)
    print(f"[manim_runner] wrote {out}", file=sys.stderr)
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
