# Demo video layout notes — what comparable Sentry Challenge demos do

Samples are all Sentry Agent Tracing Challenge submissions on DEV (same
challenge as SafeTriage). Structures below are taken from each post's own
description of its video (one post publishes a full timestamp map).

## Sample 1 — Envelope (0.5B maintenance agent)
- Post: https://dev.to/parkhaeyong78/six-identical-tool-calls-tracing-a-05b-agent-until-it-could-diagnose-a-bearing-2ffm
- Video: https://youtu.be/dKau575UiUM — 91.9 s total
- Layout (author's own summary): one alarm (a concrete incident) → the trace
  of a finished run → the trace that exposed the bug → the before/after table.
- The one-sentence project definition sits at the very top of the post
  ("What I Built", first lines); the video itself opens on the incident,
  not on an overview.

## Sample 2 — Letheia (mail agent / Stop button)
- Post: https://dev.to/aoyamari/my-agent-said-it-sent-nothing-the-mailbox-said-five-524e
- Video: https://youtu.be/QZTNFJ3jgAM — 2:45 total
- Opens with a concrete scenario posed as a question ("You ask an agent to
  e-mail five people, then you press Stop. What has it already sent?"), then
  the one-sentence definition in the same breath.
- Video body: terminal scenes replaying stored runs → the real mailbox →
  real Sentry screenshots. Results tables (holdout, release gate) close
  the post; limits are stated plainly at the end.

## Sample 3 — RELAY (coding agent, repeated-cursor bug)
- Post: https://dev.to/moumita_patra_c9d6f1d1cb1/i-gave-my-coding-agent-a-migration-note-it-missed-the-same-bug-three-times-1dm3
- Video: https://youtu.be/_oFkVwBIkus — 3:26 total, with a published chapter map:
  - 0:00–0:30 (15%) — the failure itself (repeated-cursor bug)
  - 0:30–1:00 (15%) — tool/dashboard walkthrough (how it works)
  - 1:00–1:55 (27%) — benchmark results
  - 1:55–3:26 (44%) — real Sentry waterfall investigation, honest sample
    caveats, reconciled cost
- The longest single block is the evidence/investigation at the end, not
  the introduction.

## Sample 4 — "0 vulnerabilities" (tool-calling security agent)
- Post: https://dev.to/zidanpratama_kin/my-agent-said-0-vulnerabilities-sentrys-trace-showed-42-debugging-a-tool-calling-agent-with-mac
- Video: https://www.youtube.com/embed/BOacQFmn_Ms — ~90 s total
- Layout: terminal run in `--mode buggy`, then `--mode fixed`, then the live
  Sentry traces, `gen_ai.*` span inspector, AI Agents view, and the issue.
  Problem first, fix second, platform UI last.

## Sample 5 — Shuttle (1:30 AM ride agent)
- Post: https://dev.to/mauricio_gallardo/my-agent-picked-the-right-130-am-shuttle-and-showed-me-the-wrong-ride-4064
- Video: https://www.youtube.com/embed/7EALhlJOxDQ — 49 s total
- Opens with a recorded live run; the rest replays a separate measured
  batch. The hook is a specific visible moment ("watch what happens at the
  first row swap"), not a summary.

## Common structure across the samples

1. **Total length 0:49–3:26**, most between 1:30 and 2:45.
2. **The first seconds are a concrete failure scene** — one alarm, one
   stopped run, one wrong answer. Nobody opens with a title card, a feature
   list, or an abstract overview.
3. **The one-sentence project definition comes immediately after the
   hook** (roughly the 10–20% mark), often in the same breath as the
   problem statement. This is the "what is this" beat — short, plain.
4. **A real run (terminal or live) comes early**, in the first third.
   Screenshots of the Sentry UI sit in the middle-to-late part.
5. **Results are a table, placed in the back third** — before/after
   numbers are the climax (Envelope ends on its table; RELAY gives results
   + investigation 71% of the runtime).
6. **The ending is the numbers plus stated limits** — honest caveats,
   unreconciled gaps, what was not fixed. No pitch, no call to action.

## How v3 maps onto this

| v3 segment | Sample-layout role | Approx. share |
|---|---|---|
| Three messages, all "benign" | failure-scene hook (samples 1, 3, 5) | ~12% |
| "This is SafeTriage…" + roadmap | one-sentence definition right after the hook (samples 2, 3) | ~15% |
| Architecture: cross-turn risk, four-exit audit | how it works (sample 3, second block) | ~12% |
| Terminal: invariant suite, real local run | real run in the first half (samples 2, 4, 5) | ~9% |
| Invariant results v1 → v2 | results begin (samples 1, 3) | ~10% |
| v4 frozen gates | results table (samples 1, 3) | ~17% |
| v5 canary: 25 → 12 of 60, gate 3 | results, continued | ~14% |
| Verdict card: NO-GO | numbers + stated limits as the ending (samples 1, 2, 3) | ~11% |
