# V1.2 peripherals — porting note (2026-12-27)

This directory archives the peripheral parts of **SafeTriage V1.2**, a
GPT-collaborated fork received on 2026-12-27. It is kept as
source-for-reference. **None of it is wired into the shipped pipeline,
and nothing here changes the shipped scorer, the harness, or any
number in the README or the evidence pages.**

## Provenance

- V1.2 was built from snapshot `834049f`, **not** from this
  repository's current main (`707c7a0`). Its own technical note says
  so explicitly. The two lines diverged in both directions: V1.2
  lacks the classifier v4/v5 line, the canary suites and the sealed
  holdout records, and its copies of `src/risk.py` and
  `data/verified_hotlines.json` are older than the ones shipped here.
  Those files were **not** ported and the repository versions remain
  authoritative.
- Full audit: the fork was reviewed file by file before anything was
  taken from it. The evaluation of its semantic model and of an
  integration experiment built on it are recorded in
  `docs/semantic-signal-experiments.md`. Verdict there: **NO-GO** —
  the semantic signal was not promoted, in any form.

## What was ported

| Directory | Contents |
|---|---|
| `workbench/` | Offline workbench web app sources (HTML/CSS/JS templates; `index.html` contains build placeholders that `scripts/build_studio.py` in the fork filled in) |
| `desktop/` | Windows desktop host sources (C# / WebView2, `build.ps1`, launcher and environment-check `.cmd` scripts) |
| `checks/` | The fork's smoke-check scripts for the workbench/desktop stack (browser, SQLite, durability) |

## What was deliberately not ported, and why

- **`src/semantic.py` + `src/semantic_model.json`** — the semantic
  scope classifier. It failed the frozen canary gates as a standalone
  classifier (TP controls 2/20 against a ≥ 18/20 gate) and failed a
  pre-registered integration experiment as an auxiliary guard (see
  `docs/semantic-signal-experiments.md`). Rejected signals do not
  enter the main line.
- **`src/studio.py`, `src/studio_policy.json`,
  `scripts/build_studio.py`** — the workbench's Python backend and
  build script. `studio.py` imports the semantic module at module
  level (`from .semantic import decide, MODES`); even its "rules"
  mode routes through `semantic.decide`, so it cannot be decoupled
  from the rejected model without rewriting its core decision path —
  at which point it would no longer be the artefact that was
  evaluated. The build script additionally depends on the fork's own
  `src/` layout (`src.tools`, `src.guardrails`, `src.entities`),
  which this repository does not have.
- **The prebuilt `SafeTriage.exe` and its WebView2 runtime DLLs** —
  not ported. The binary was never verified on a real Windows machine
  (the fork's own documentation says the same), its consistency with
  the C# sources in `desktop/` was never verified, and the app it
  hosts embeds the rejected semantic model. The C# sources are here
  for anyone who wants to build it themselves.
- **`data/semantic/`** (the model's 144 self-authored training
  sentences and its self-built 64-pair challenge set), the fork's
  semantic tests, its `docs/` pages, its PDF report and the built
  single-file `SafeTriage.html` — all are either part of the rejected
  model line or build outputs of it. The challenge-set figures
  (62/64, F1 0.968) come from a set designed by the same process that
  designed the rules; they are not used anywhere in this repository
  as evidence of classifier performance.

## Dependency warning

The ported workbench engine (`workbench/engine.js`) is the JavaScript
twin of the fork's `studio.py` and, by default, loads the semantic
model JSON (`require("../src/semantic_model.json")`). Because that
model is not ported, **the workbench as archived here will not run
end-to-end**, and making it run would require reintroducing the
rejected signal. That is accepted and intentional: this bundle
preserves the fork's peripheral engineering (UI, desktop hosting,
local persistence, smoke checks) for reference and possible future
reuse, without importing an evaluation-rejected model into the
project.
