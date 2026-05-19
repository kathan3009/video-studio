# Format: podcast_clip — multi-speaker vertical highlight

For cutting a 30–90s highlight from a longer podcast / interview / panel into a vertical
(9:16) or square (1:1) clip with diarized captions and active-speaker emphasis.

## Output spec

- **Resolution:** 1080×1920 (default) or 1080×1080 (square mode)
- **Layout (9:16):** Multi-speaker grid — each speaker gets a panel; active speaker brightened, inactive dimmed to 60%
- **Layout (1:1):** Single active-speaker face-cam with name label
- **Captions:** 2-word UPPERCASE chunks (Inter Black 72), lower-third, speaker-colored
- **Pop-in animation** on each chunk: `\t(0,80,\fscx105\fscy105)`

## Pipeline

1. **Source.** Long-form podcast video file or audio-only (will pair audio with a static frame per speaker).
2. **Transcribe + diarize.** `helpers/transcribe.py` with `--diarize` (WhisperX) → per-word speaker labels.
3. **Highlight selection.** LLM reads packed transcript → identifies the best self-contained 30–90s clip (hook + payoff + no dangling references). User confirms or picks a different span.
4. **Refine.** `helpers/refine_srt.py` fixes proper nouns from project memory.
5. **Layout.** Auto-detect number of speakers in selected span. 1 → square mode. 2 → side-by-side. 3+ → 2×N grid.
6. **Captions.** `scripts/srt_to_ass.py work/clip.refined.srt work/clip.ass --style podcast`. Active-speaker color override per cue.
7. **Compose.** Hard cuts only; lower-third caption band; subtle voice loudnorm to −14 LUFS (no music by default).
8. **Self-eval.** Speaker labels match WhisperX output? Captions don't overlap face? Audio mean in range?

## Speaker colors (default palette)

- S0 → `#FFD60A` amber
- S1 → `#00C2FF` cyan
- S2 → `#FF7AB6` pink
- S3 → `#7CFFB2` mint
- S4 → `#C19BFF` lavender

Override with `--speaker-colors S0=#fff,S1=#ccc` in chat.

## Selection heuristics for "best clip"

When the user says "find the best 60s":
- Prefer spans with a self-contained Q&A
- Prefer spans that start with a strong opener (rhetorical question, contrarian claim, specific number)
- Prefer spans that end with a payoff / punchline / actionable conclusion
- Avoid spans with unresolved references ("like I said earlier", "the thing we just talked about")
- Avoid mid-thought starts/ends
