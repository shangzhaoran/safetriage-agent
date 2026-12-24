# Demo video v4 — re-shoot plan (supersedes docs/video-script.md)

## Why the current video gets replaced

The shipped cut (`docs/demo/safetriage-demo.mp4`, 150 s, 1080p) is a
slide deck with narration: 8 static scene cards rendered by
`scripts/build_video.py` plus flite TTS. Nothing in it is a real screen:
no report page scroll, no Sentry backend, no terminal run. Its closing
line is a disclaimer sentence. It also predates the ESConv public run,
so its results story is incomplete. Do not publish it.

## New cut — storyboard (target 2:20–2:40, real screens only)

| Time | Visual (real capture) | Voiceover beats |
|---|---|---|
| 0:00–0:15 | Report page top: title + KPI cards, slow scroll | Three benign-looking turns; the trajectory is the story |
| 0:15–0:35 | Report page waterfall section: v1 track vs v2 track | Single-turn never escalates; accumulation crosses 0.62 at turn 3 |
| 0:35–0:55 | Risk trajectory chart on report page; threshold replay table | Why 0.62: replay at 0.52 / 0.72 shown on screen |
| 0:55–1:15 | Four-exit matrix + F1 dumbbell on report page | Canary leaks 31 → 0; phone F1 0.933 → 1.0; hotline false-kills 0 |
| 1:15–1:40 | Sentry backend (real project): Agents overview → trace waterfall → Issues | One waterfall shows empty result → guardrail → fallback; token usage in-span |
| 1:40–2:05 | Report page ESConv section: chart + table; terminal running `scripts/run_public_eval.py` live | 1,300 real conversations; escalation rises with self-reported intensity; classifier coverage 610/19,989 turns — the measured bottleneck and the next milestone |
| 2:05–2:25 | Terminal: `pytest` 25 passed; `egress_check.py --exit-code` clean | Every number re-runnable from artifacts |
| 2:25–2:40 | Report page footer + repo URL card | "The tool returned 200 and this turn looks fine should never be the end of the story." |

## Production steps

1. Rebuild the report page (`scripts/build_report.py`) so the ESConv
   section and chart are on screen.
2. Screen-record at 1280×720+ in a clean browser profile: report page
   scroll-through, then the Sentry project (org `safetriage-agent`,
   run filter `run-20261223-085142-6248`), then terminal runs
   (`run_public_eval.py`, `pytest`, `egress_check.py`). No DSN, email,
   or raw conversation text in frame; ESConv terminal output shows
   aggregate JSON only.
3. Voiceover: recorded human voice preferred; if TTS, use a natural
   neural voice (not flite). ~150 wpm, burned-in subtitles, −14 LUFS.
4. Thumbnail: the ESConv chart or the risk curve crossing 0.62 — a real
   frame from the video, no stock art.
5. Upload as a new unlisted video; update the DEV post link only after
   the parent approves publishing. Old video stays unpublished.
