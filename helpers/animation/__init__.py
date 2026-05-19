"""Animation overlay renderers — dispatched by the EDL planner in parallel sub-agents.

Each script in the user's content can contain ``[overlay: <spec>]`` markers. The EDL
planner extracts these, the main agent spawns one parallel sub-agent per overlay, each
sub-agent picks a runner (manim / remotion / pil) based on the overlay spec, renders the
overlay to a transparent PNG sequence or WebM, and the composer overlays them at render
time.

Runners:

    manim_runner    — for math/physics/algorithm animations. Spec is a high-level concept
                      ("plot of latency vs request count") which the sub-agent turns into
                      a Manim scene.
    remotion_runner — for kinetic typography, lower-thirds, UI element animations.
                      Sub-agent writes a Remotion JSX component.
    pil_runner      — for static graphics with simple animation (fade, slide). Cheap,
                      fast, no sub-agent overhead.

Output: ``work/overlays/<overlay_id>.mov`` (alpha-channel, ProRes 4444 or WebM VP9).

PHASE: P5
"""
