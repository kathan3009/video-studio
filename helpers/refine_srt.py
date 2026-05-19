"""Refine a raw Whisper SRT — fix brand names, domains, jargon, acronym casing.

Required step before captions burn. Reel-editor's hard-won rule: never ship a video with
the user's product name spelled wrong in big white letters.

Reads ``<stem>.srt`` + product memory (``~/.claude/projects/<slug>/memory/*-memory.md``)
+ working directory context (README, CLAUDE.md, marketing copy) and produces
``<stem>.refined.srt`` with **identical timestamps** but fixed text.

Common error categories the refinement pass should catch:

    Type                          Wrong (example)        Right (context)
    --------------------------    ---------------------- -----------------------
    Brand split into words        "Acme co-pilot"        "AcmeCopilot"
    Brand merged together         "acmecopilot"          "Acme Copilot"
    Domain phoneticised           "example dot A I"      "example.ai"
    Domain misspelled phonetically "acmey.ai"            "acme.ai"
    Acronym wrong-cased           "Artcs"                "RTCS"
    Lowercase company name        "openai"               "OpenAI"

Rules:
- Don't invent content. Don't change cue boundaries. Don't merge or drop cues.
- If a cue is genuinely unintelligible, leave it.
- If brand name is mangled and no canonical spelling is found, leave it AND surface the
  uncertainty to the user before captions burn.

Optional translation mode (--translate <lang>) writes ``<stem>.refined.<lang>.srt`` for
multilingual caption burns. Same timestamps, translated text.

Usage:
    uv run python helpers/refine_srt.py <stem>.srt [--memory <path>] [--translate es]

PHASE: P1
"""
import argparse
import sys
from pathlib import Path


def refine(srt_path: Path, memory_paths: list[Path], translate: str | None = None) -> Path:
    """Refine an SRT against product memory. Returns path to the refined SRT.

    TODO(P1): parse SRT, read memory, call LLM (or in-Claude-Code: read directly) to fix
    each cue, preserve timestamps, write <stem>.refined.srt. If translate is set, also
    write <stem>.refined.<lang>.srt.
    """
    raise NotImplementedError("P1 — implement LLM-driven SRT refinement")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("srt", type=Path)
    ap.add_argument("--memory", action="append", type=Path, default=[])
    ap.add_argument("--translate", default=None, help="target language code (e.g. es, fr)")
    args = ap.parse_args()
    out = refine(args.srt, args.memory, args.translate)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
