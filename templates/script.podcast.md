# Selection script — podcast clip (no pre-recording needed)

Podcast clips are cut from existing long-form footage. You don't write a script — you
**select a span** of an existing recording.

## What this template captures

When asking the agent to make a podcast clip, you can supply this template filled-out to
help it pick the best span:

```
Source: <path to long-form video or audio>
Duration target: 60s | 90s | 30s
Topic to highlight: <what the clip should be about>
Speakers: <names + speaker labels — e.g. "S0=Host, S1=Guest">

Must include:
  - [ ] <specific moment, by approximate timestamp or content>

Must avoid:
  - [ ] <unresolved references like "as I said earlier">
  - [ ] <off-topic tangents>
  - [ ] <PII or unannounced topics>
```

## Default selection heuristics

If you don't supply preferences, the agent picks the best clip using:

- Prefer spans with a self-contained Q&A
- Prefer spans starting with a strong opener (rhetorical question, contrarian claim, specific number)
- Prefer spans ending with a payoff (punchline, actionable conclusion, surprising stat)
- Avoid spans with unresolved references
- Avoid mid-thought starts/ends

## Layout

| Speaker count in clip | Default layout |
|---|---|
| 1 | Square (1:1) face-cam |
| 2 | Side-by-side vertical grid |
| 3+ | 2×N vertical grid |

Active speaker brightens; inactive dims to 60%.

## Inline overrides

In chat, after the agent has suggested a clip:

> trim it to start at 18:42 instead
> use blue for the host, amber for the guest
> make it square instead of vertical
> add the guest's name as a lower-third title at the start
