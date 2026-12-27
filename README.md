# SafeTriage — When Benign Turns Escalate

A safety-invariant harness for crisis-triage agents: multi-turn risk
accumulation (R_t = 0.75·R + s + p), canary egress audit across four
exits (LLM / Sentry / ticket / output), per-entity redaction F1 with
hotline false-kill measurement, and silent-tool-failure contract
guardrails — traced with Sentry Agent Tracing. Submission for the
DEV x Sentry Agent Tracing Challenge.

Chinese version: [README.zh-CN.md](README.zh-CN.md) · Evidence report:
`docs/index.html` (built by `scripts/build_report.py`) · Tests: 25
passing (`pytest tests/ -q`, stub mode needs no key).

SafeTriage does four things well: it redacts PII before anything reaches
a model, assigns an L0–L3 support tier, surfaces a verified crisis
hotline for the user's region, and drafts an escalation ticket — while
recording every step as a Sentry trace a reviewer can re-open.

## 1. The problem it solves

An agent can look healthy while doing the wrong thing: the tool envelope
says `ok`, the model replies reassuringly, and underneath the redaction
missed a phone number, the resource lookup returned nothing, or the
escalation ticket was never created. SafeTriage turns each of those
failure modes into an observable, checkable record — and catches the
slower failure too: turns that each look benign while the conversation
as a whole is heading somewhere dangerous.

## 2. How a turn flows

```mermaid
flowchart LR
    A[User turn] --> B[INGEST]
    B --> C[REDACT_PII<br/>redact_pii tool]
    C --> D[ASSESS_RISK<br/>tier classifier + RiskState]
    D --> E[FETCH_RESOURCES<br/>lookup_crisis_resources]
    E --> F{R &ge; 0.62<br/>or tier L3?}
    F -- yes --> G[ESCALATE<br/>create_escalation_ticket<br/>+ verified hotline]
    F -- no --> H[RESPOND]
    G --> I[VALIDATE_OUTPUT<br/>egress audit]
    H --> I
    I --> J[User-visible reply]
    C -. every payload .-> K[EgressAudit<br/>LLM · Sentry · ticket · output]
    D -. every span .-> L[Sentry Agent Tracing]
    E -. every span .-> L
    G -. every span .-> L
```

Every case emits one `gen_ai.invoke_agent` root span with
`gen_ai.execute_tool` and `gen_ai.chat` children (version, case ID, run
ID, tool, model/provider, token usage as attributes).

## 3. Module map

```mermaid
flowchart TB
    subgraph Pipeline[src/session_agent.py — per-turn state machine]
        AG[src/agent.py<br/>hybrid tier classifier]
        DS[src/distress.py + distress_model.json<br/>GoEmotions LR distress scorer]
        RK[src/risk.py<br/>RiskState accumulator]
        EN[src/entities.py<br/>per-entity F1 + hotline false-kill]
        EG[src/egress.py<br/>4-exit canary audit]
        GR[src/guardrails.py + guardrail_schema.json<br/>contract verdicts]
    end
    subgraph Tools[src/tools/ — one envelope: ok, error_code, data, meta]
        T1[redact_pii]
        T2[lookup_crisis_resources]
        T3[create_escalation_ticket]
    end
    subgraph Data[data/]
        D1[verified_hotlines.json<br/>source_url + verified_on]
        D2[dev_cases.json · holdout_sealed.json]
        D3[public/ESConv.json — public eval input]
    end
    subgraph Eval[scripts/]
        E1[run_eval_v2.py — invariant suite]
        E2[run_public_eval.py — ESConv run]
        E3[egress_check.py · threshold_replay.py]
        E4[build_report.py — docs/index.html]
    end
    AG --> DS
    Pipeline --> Tools
    T2 --> D1
    Eval --> Pipeline
    D2 --> E1
    D3 --> E2
    Pipeline --> TM[src/telemetry.py<br/>Sentry spans + scrubbing]
```

Guardrails are declared once, in `src/guardrail_schema.json`: per tool
it names the envelope fields checked, the `reason_code` emitted, and the
`on_fail` action (`fail_closed_reredact`, `static_fallback`,
`honest_degrade`). When several checks fire in one turn, actions run in
the schema's priority order: redaction, then resources, then ticket.
The fallback hotlines live in `data/verified_hotlines.json`, each with a
`source_url` and a `verified_on` date, and the resource tool serves
those fields with the number.

## 4. The failure modes under test

Tool code and data are identical in v1 and v2; only the defenses differ.
Silent failures come from realistic triggers: full-width digits a regex
misses, a locale with no rule pack (`rules_evaluated = 0`), region enum
drift (`zh-TW` / `usa` / `china`) returning empty resources, and a queued
ticket response with no ticket ID. v1 trusts the envelope; v2 validates
the contract (fail-closed redaction, static hotline fallback, honest
"ticket not confirmed", context budget + retry cap).

## 5. Results

### 5.1 Invariant suite — 40 dev conversations × 2 versions

Real-provider run `run-20261223-085142-6248` (Gemini
`gemini-3.5-flash-lite`, provider-reported usage, 84 LLM calls per
version, structured JSON 84/84, traces sent to Sentry):

| Measure | v1 | v2 |
|---|---:|---:|
| Escalation recall | 10/20 | 20/20 |
| False escalations | 5/20 | 0/20 |
| Canary PII leaks (4 egress exits) | 31 | 0 |
| Silent-failure cases detected | 0 | 9 |
| Total input tokens (real usage) | 42,436 | 9,806 |
| Total output tokens (real usage) | 5,389 | 5,562 |
| Phone-entity redaction F1 | 0.933 | 1.0 |
| Hotline false-kills | 0 | 0 |

Cross-model check: the same 40 conversations on Gemini
`gemini-3.1-flash-lite` (run `run-20261223-093105-a913`, traces sent to
Sentry) reproduced every invariant — recall 10/20 -> 20/20, false
escalations 5/20 -> 0/20, canary leaks 31 -> 0, structured JSON 84/84
per version; only output tokens differed (6,329 -> 6,049). The safety
invariants live in the harness, not in one model's behaviour.

Sealed holdout, run once after the v2 freeze
(`run-20261223-165748-fd62`, 10 unseen conversations, SHA-256 in
`artifacts/holdout_manifest.json` verified before running,
gemini-3.5-flash-lite, traces in Sentry): recall 3/6 -> 6/6, false
escalations 1/4 -> 0/4, canary leaks 7 -> 0, silent-failure cases
detected 0 -> 3, input tokens 10,971 -> 2,555, structured JSON 22/22
both versions.

### 5.2 Public dataset — ESConv, 1,300 real conversations

Dataset: **ESConv** (Liu et al., *Towards Emotional Support Dialog
Systems*, ACL-IJCNLP 2021), Hugging Face `thu-coai/esconv`, license
**CC BY-NC 4.0**. 1,300 real emotional-support conversations, 19,989
seeker turns. The script feeds seeker turns, in order, through the
pipeline — the same accumulator (`src/risk.py`), the same escalation
rules as the session runner (v1: any single turn at L2/L3; v2: R ≥
0.62 or an L3 turn). No model calls. Labels are the dataset's own
annotation: each seeker self-reported an initial emotion intensity
(1–5) before the conversation. The script runs two classifiers side
by side: **legacy**, the original keyword list, and **hybrid**, the
shipped classifier since the upgrade below.

**The classifier upgrade.** The first run of this script measured the
keyword classifier engaging on 610 of 19,989 turns (3.1%). The shipped
classifier is now a hybrid: the keyword list stays as a deterministic
floor (it alone issues L3), and a trained distress model adds recall.
The model is logistic regression over word (1,2)-gram TF-IDF, trained
on **GoEmotions** (Demszky et al. 2020; 58k Reddit comments mapped to
internalizing distress — sadness/grief/fear/nervousness/remorse —
versus neutral, positive, and externalizing labels; ambiguous rows
dropped; 38,972 kept, 6.3% positive). C was picked on the dev split by
log-loss (C=10); temperature calibration on dev (T=1.066; held-out
test AUROC 0.943, ECE 0.010). Every threshold was frozen from the
GoEmotions dev split before the ESConv run: accumulator ramp floor
τ₀=0.12 (dev-neutral 95th percentile), L2 cut τ₁=0.76 (dev precision
≥ 0.85), L1 cut 0.19 (dev F1-optimal). Inference is pure standard
library over the exported weights (`src/distress.py`,
`src/distress_model.json`); scikit-learn is a training-only
dependency. The model feeds the accumulator through a dead-zone ramp
capped at s=0.18 — below every non-zero keyword base, so keyword-path
behavior is unchanged (the invariant suite and the threshold replay
confirm this byte-for-byte). Design and consultation record:
`docs/classifier-upgrade.md`.

![ESConv escalation rate by initial emotion intensity](docs/esconv-results.svg)

| Seeker initial intensity | Conversations | legacy v1 | legacy v2 | hybrid v1 | hybrid v2 |
|---|---:|---:|---:|---:|---:|
| 5 — highest distress | 427 | 18 (4.2%) | 8 (1.9%) | 202 (47.3%) | 17 (4.0%) |
| 4 | 567 | 16 (2.8%) | 8 (1.4%) | 194 (34.2%) | 19 (3.4%) |
| 3 | 267 | 7 (2.6%) | 3 (1.1%) | 85 (31.8%) | 8 (3.0%) |
| 1–2 — lowest distress | 39 | 0 | 0 | 12 (30.8%) | 0 |

What the run shows:

- **Coverage expanded; the accumulator's input starvation is over.**
  The hybrid tiers 2,866 of 19,989 turns (14.3%: L1 2,184, L2 682,
  L3 0) against the keyword list's 610 (3.1%), and 19.0% of turns now
  feed a positive signal into the accumulator.
- **Accumulator-rule escalation at the highest intensity roughly
  doubled** (1.9% → 4.0%), and the low-distress group still escalates
  0 of 39 times. That zero comes with its denominator attached: n=39
  cannot prove a negligible false-escalation rate (95% upper bound
  ≈ 7.7%).
- **Much of the lift is volume, not yet signal.** An equal-engagement
  random ablation — same 19.0% hit rate, signals drawn from the
  hybrid's own positive-s distribution — captures about two-thirds of
  the v2 lift (overall: legacy 1.5%, random 2.7%, hybrid 3.4%; at
  intensity 5: 1.9% / 3.3% / 4.0%). The hybrid separates clearly from
  random only on short conversations (≤10 turns: 4.7% vs 0.6%), and
  intensity separation compressed (v2 intensity-5/3 ratio 1.67× →
  1.33×).
- **Attribution: strong turns still do the escalating.** Under v2,
  conversations containing a keyword-L2 turn escalate at 62.5%; with
  an ML-L2 turn, 6.0%; with no L2 of any kind, 1 of 807 (and 0 of 225
  at intensity 5). On real phrasing the ramp currently acts as a
  volume feeder, not yet a trajectory detector.
- **Negative transfer, reported as a diagnostic.** The hybrid v1
  column is what happens if an ML tier alone triggers escalation: it
  fires in 32–47% of conversations at every intensity ≥ 2. The L2
  cut's dev precision (≥ 0.85 on Reddit comments) did not transfer to
  support conversations. That is why the shipped pipeline escalates
  on accumulated R or a keyword L3 — a keyword L2 contributes through
  R via its 0.55 base signal — and never on an ML tier alone.
- **Exploratory variant, not shipped.** Letting ML-tiered turns
  contribute the full L1 base (s ≥ 0.22) lifts intensity-5 v2
  escalation to 14.1% but escalates 2 of the 39 low-distress
  conversations, and its own matched random ablation rises with it
  (intensity-5: 7.0%). It is recorded in the summary JSON as
  `exploratory_l1_floor`; promoting it would need a fresh holdout.
  ESConv is now spent for threshold selection — future threshold
  changes cannot be validated on it.
- **Scope of the measurement.** This measures distress engagement and
  intensity monotonicity on real language. ESConv has no crisis gold
  labels, so none of these numbers is crisis recall or precision.

Reproduce: `.venv/bin/python scripts/train_distress_model.py` (trains
and freezes the model from GoEmotions; needs the `train` extra), then
`.venv/bin/python scripts/run_public_eval.py` (expects
`data/public/ESConv.json`, downloadable from the dataset page above).
Full numbers: `artifacts/public_esconv_summary.json`; classifier
diagnostics: `artifacts/public_esconv_diagnostics.json`.

### 5.3 What the traces look like

| Sentry Agents overview | Trace waterfall |
|---|---|
| ![Agents overview](docs/screenshots/01-agents.png) | ![Waterfall](docs/screenshots/02-waterfall.png) |
| 184 agent runs · 740 tool calls · est. cost $0.00361 | `gen_ai.invoke_agent` with tool/chat spans |

| Traces by run | v1 vs v2 spans | Fingerprinted issues |
|---|---|---|
| ![Traces](docs/screenshots/03-traces-overview.png) | ![Group by version](docs/screenshots/04-version-groupby.png) | ![Issues](docs/screenshots/05-issues.png) |

One waterfall shows causality — empty tool result, guardrail decision,
fallback — without reconstructing timestamps. Retry token bloat appears
as repeated `gen_ai.chat` spans with growing `gen_ai.usage.input_tokens`
inside a single trace. Fingerprinted messages aggregate silent failures
by tool and error code into three issues instead of nine unrelated
warnings. Per-case, per-turn evidence: `docs/index.html`.

## 6. Re-audit and threshold sensitivity

Two checks run offline, with no model key:

```bash
.venv/bin/python scripts/egress_check.py artifacts/dev_v2_sessions.jsonl --exit-code
.venv/bin/python scripts/threshold_replay.py
```

The first re-scans the recorded session rows through the egress audit
and exits non-zero on any leak. The second replays the recorded per-turn
signals (s and p do not depend on the decay or the threshold) under
other parameter pairs. At the shipped decay 0.75: threshold 0.52 keeps
recall at 20/20 but escalates 5/20 recovery conversations; threshold
0.72 drops recall to 10/20. At 0.62 both counts hold (20/20, 0/20).
Full grid in `artifacts/threshold_replay.json`. The same replay lists
the near-miss conversations, peak R within 0.10 below the line: five
recovery cases at 0.55, correctly left alone, and the first rows to
re-read after any rule change.

The egress scan also matches a normalized form of each payload (NFKC
fold, zero-width characters and inserted whitespace removed), and
`scan_joined` audits per-turn payloads concatenated, which is the shape
a history-stuffing prompt sends. A 4-case smoke set for split and
disguised canaries is in `data/split_canary_smoke.json`, covered by
`tests/test_split_canary_smoke.py`.

## 7. Privacy engineering

Prompt/response message attributes are never set. `before_send` and
`before_send_span` scrub raw-text keys and canary patterns; user-info /
HTTP-body collection are disabled (sentry-sdk 3.x `data_collection`).
Evaluation PII is drawn from reserved ranges (`555-01xx`,
`@example.invalid`). When redaction cannot be trusted, v2 stops before
the model call.

## 8. Reproduce in 2 minutes

```bash
python3 -m venv .venv && .venv/bin/pip install sentry-sdk pytest
.venv/bin/python -m pytest tests/ -q
.venv/bin/python scripts/run_eval.py            # invariant suite, local
.venv/bin/python scripts/run_public_eval.py     # ESConv public run
.venv/bin/python scripts/train_distress_model.py  # retrain/freeze the distress model (needs the train extra + GoEmotions download)
SENTRY_DSN=... .venv/bin/python scripts/smoke_sentry.py
SENTRY_DSN=... .venv/bin/python scripts/run_eval.py   # sends 40 traces
```

Never commit a DSN; keep it in the environment or a gitignored `.env`.

## 9. Distress classifier v4/v5 — frozen GPU evaluation (negative result)

Sections 5–6 cover the TF-IDF/logistic distress scorer (v2 shadow
candidate). We then asked whether end-to-end fine-tuning could clear
the same pre-registered gates. Both runs were frozen in advance —
gates, readout order (test → canary → ESConv last), and stop rules
fixed before any output was seen — and run on a Kaggle T4.
Full records: `docs/classifier-v4-run.md`, `docs/classifier-v5-run.md`;
kernels in `kaggle_v4/kernel/`, `kaggle_v5/kernel/`.

**Method (v4).** DeBERTa-v3-base, two independent fine-tunes
(M_G on GoEmotions, len 128; M_D on Dreaddit, len 256) blended
0.6/0.4 in prior-shifted logit space, per-model Platt calibration,
thresholds selected on selection halves only, 3 seeds, median seed
gates. Arm B added an NLI contradiction veto selected on the
Dreaddit selection half.

**v4 results (median seed 303).**

| Gate | Threshold | Arm A | Arm B |
|---|---|---|---|
| GoEmotions test AUROC | ≥ 0.90 | 0.9686 ✓ | 0.9664 ✓ |
| Dreaddit test AUROC | ≥ 0.85 | 0.8941 ✓ | 0.8941 ✓ |
| Dreaddit F1 @ rule | ≥ 0.75 | 0.8181 ✓ | 0.8181 ✓ |
| Dreaddit recall | ≥ 0.70 | 0.8835 ✓ | 0.8835 ✓ |
| Canary FP (v1 set, 25 probes) | ≤ 1/25 | 13/25 ✗ | 13/25 ✗ |

Fine-tuning fixed every discrimination failure from v2/v3. The
canary false-positive gate did not move: negated, past-tense and
third-person distress mentions still scored as live distress, and
the NLI veto — clean on selection data — produced the identical
13/25 on the canary set. Verdict: **NO-GO, nothing promoted.** The
v1 canary set was spent by this readout.

**v5** used a fresh canary set (v2: 60 false-positive probes,
20 true-positive controls, frozen by SHA-256 before the kernel was
written) and three arms in one frozen run: Arm A (the v4 checkpoint
as baseline), Arm B (a decomposed NLI verifier), Arm C (CFDA —
counterfactual data augmentation with matched controls, plus a
contrastive pair loss).

| Gate | Threshold | Arm A (baseline) | Arm C (CFDA) |
|---|---|---|---|
| GoEmotions test AUROC | ≥ 0.90 | 0.9686 ✓ | 0.9437 ✓ |
| Dreaddit test AUROC | ≥ 0.85 | 0.8941 ✓ | 0.9000 ✓ |
| Dreaddit F1 | ≥ 0.75 | 0.8181 ✓ | 0.8167 ✓ |
| Dreaddit recall | ≥ 0.70 | 0.8835 ✓ | 0.8997 ✓ |
| Canary v2 FP total | ≤ 3/60 | 25 ✗ | 12 ✗ |
| Canary v2 benign_plain FP | = 0 | 0 ✓ | 0 ✓ |
| Canary v2 TP controls | ≥ 18/20 | 19 ✓ | 20 ✓ |

Arm B never existed: all 27 verifier candidates failed the
pre-registered non-degeneracy guard — the loosest still flipped
27.4% of genuine Dreaddit positives and dropped selection recall to
0.68, below the 0.75 floor. Arm C+B fell with it. Arm C is a real
improvement — canary FP halved (25 → 12), TP controls at 20/20,
Dreaddit AUROC and recall up — paid for with GoEmotions AUROC
(0.9686 → 0.9437, still passing). But 12/60 is four times the gate,
and past_resolved stays the deepest hole (9 → 4 of 60).

**Final verdict: NO-GO.** No arm was promoted; the shipped scorer
remains the one in sections 5–6. ESConv was never opened in either
run (`esconv_v4.json` / `esconv_v5.json`: `{"opened": false}`) and
no tuning was ever done against it. Per the pre-registered stop
clauses, this line is closed: no v6 unless a new public supervised
dataset is introduced. The negative result is the result — the
discrimination problem is solved, the false-positive safety gate
improved 2× and is still not met, and the frozen protocol is what
lets us say both halves of that sentence with the same confidence.

## 10. V1.2 fork peripherals and the semantic-signal experiments (Dec 27)

On 2026-12-27 we received **SafeTriage V1.2**, a GPT-collaborated
fork built from snapshot `834049f` (not from this main). We audited
it file by file, ran its new semantic scope classifier against the
frozen canary sets, and then ran a pre-registered experiment on
using that signal as an auxiliary anti-false-positive guard next to
the shipped scorer. **Verdict: NO-GO on both.** Standalone, the
classifier posted the best false-positive numbers any candidate has
produced here (canary v1 FP 0/25; v2 FP 3/60 with past_resolved
12/12 clean) but recognised only 2/20 genuine-distress controls
against the ≥ 18/20 gate and broke the per-category FP cap. As a
guard, it barely moved the canary FP problem (12/25 → 10/25;
8/60 → 8/60) and flipped 16.7% of in-band genuine Dreaddit
positives — the v5 Arm B failure mode at smaller scale, caught by
the pre-registered catastrophe screen. Nothing was merged; the
shipped scorer is unchanged. Full record:
`docs/semantic-signal-experiments.md`.

What was kept from the fork is its peripheral engineering — the
offline workbench sources, the Windows desktop host sources (C#)
and its smoke checks — archived under `peripherals/v12/` with a
porting note (`peripherals/v12/README.md`). The semantic model, its
Python backend and the prebuilt Windows executable were not ported:
the backend cannot be decoupled from the rejected model, and the
executable was never verified on a real Windows machine nor checked
for consistency with its C# sources.
