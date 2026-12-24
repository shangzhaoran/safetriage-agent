# Classifier v2: two-corpus blend, benchmark targets, and an honest scorecard (2026-12-24)

## Why this round exists

The user asked two questions the v1 upgrade could not answer: what
*should* the engagement rate and the intensity-5 escalation rate be
(objectively, from published benchmarks — not vibes), and can the
classifier reach that line by general improvement rather than by
fitting the public eval set? This round pre-registered targets from
the literature, froze every design choice on non-ESConv data, ran
ESConv exactly once, and reports the gaps as they fell.

Targets and their sources: `docs/benchmark-targets.md` (written
before the run; amended pre-run after consultation rounds 1–2, with
the amendments recorded in that file). Anchors: suicide-risk ML
meta-analyses (pooled AUC 0.86, sensitivity 0.66 — a harder clinical
task), Dreaddit stress detection (Turcan & McKeown 2019: LR
F1 = 0.798; later transformers AUROC 0.89–0.93), Crisis Text Line
operational data (~20% of help-seeking conversations show
serious-risk signs; ~3% imminent risk).

## What shipped (as an evaluated candidate — see promotion decision)

- **Architecture**: two separately trained logistic regressions —
  M_G on GoEmotions (v1 label mapping), M_D on Dreaddit (binary
  stress; dev carved from train by post_id) — each word (1,2)-gram +
  char_wb (3,5)-gram TF-IDF, NegEx-style negation-scope marking in
  the shared preprocessor (round-3 amendment: 3-token scope, contrast
  conjunctions break scope, `*n't` cues).
- **Calibration/blend**: per-corpus Platt fitted on a calibration
  half of dev only; all selection on the disjoint selection half.
  Both models prior-shifted in logit space to a declared π₀ = 0.15;
  blend w_G = 0.6 / w_D = 0.4 with weight renormalization for M_D's
  short-turn guard (wD_eff = 0.4·min(1, n_matched/5),
  wG_eff = 1 − wD_eff).
- **Frozen parameters** (dev-selection data only): τ₀ = 0.1543
  (GoEmotions dev negatives p95); τ₁ = 0.40 (smallest cut ≥ τ₀+0.25
  with LR⁺ ≥ 12 on GoEmotions dev and LR⁺ ≥ 4 on Dreaddit dev;
  actual LR⁺ 43.7 / 4.32, no fallback); L1 cut = τ₀ (Youden optimum
  fell below τ₀, clamped); s_max = 0.22 (correlated stream-simulation
  grid **feasible**: central scenario crossing 50.1% by turn 10,
  iid-negative 0.0% at T=15, sticky-negative 5.0% at T=30).
- **Runtime**: pure stdlib (`src/distress_v2.py`), 2.3 MB weights,
  sklearn↔stdlib parity max |Δp| = 3.1e-07 over 95 texts.
- Training: `scripts/train_distress_v2.py`; full metrics in
  `artifacts/distress_training_v2.json` and `artifacts/canary_v2.json`.

## Non-ESConv gates

| Gate | Target | Result | Verdict |
|---|---|---|---|
| GoEmotions test AUROC (blend) | ≥ 0.90 | 0.955 | pass |
| Dreaddit test AUROC (blend) | ≥ 0.85 | 0.821 | **fail** |
| Dreaddit test F1 @ L1 cut | ≥ 0.75 | 0.763 | pass |
| Dreaddit test recall @ L1 cut | ≥ 0.70 | 0.873 | pass |
| ECE (selection half, pre-shift) | ≤ 0.05 each | G 0.008 / D 0.066 | G pass, **D fail** (accept-and-report, round 3) |
| Dreaddit LODO AUROC | mean ≥ 0.82, worst ≥ 0.75 | 0.858 / 0.801 | pass |
| Canary FP probes @ L1 cut | ≤ 5% | 48% (negation 4/5, past-tense 5/5, third-person 2/5, benign 1/10) | **fail** |
| s_max grid | feasible | feasible at 0.22 | pass |

The canary failure is structural, and it is now precisely
characterized: char_wb grams leak distress lexemes out of `NOT_`
tokens ("depre…" inside "not_depressed"), and a linear bag-of-words
model has no representation for tense or perspective. Negation
marking was tried, measured, and did not fix its target slice; we
stopped there rather than loop on dev cosmetics.

## ESConv readout (single frozen run; `artifacts/public_esconv_summary.json`, key `hybrid2_*`)

| Target | Line | Result | Verdict |
|---|---|---|---|
| T2 intensity-5 v2 escalation | 15–25% band | **19.0%** (81/427), Wilson 95% CI [15.5, 23.0] | **pass** (v1 hybrid: 4.0%) |
| T3 low-distress discrimination | peak-R AUROC ≥ 0.75 | 0.635, bootstrap CI [0.55, 0.73]; low-group escalation 4/39 = 10.3% | **fail** |
| T4 monotonicity | non-decreasing 3→4→5 | 10.5% → 12.0% → 19.0% (also under 10-turn truncation); Spearman ρ = 0.116 | pass (weak) |
| T5 signal, not volume | ≥ 2× matched random ablation | 19.0% vs 8.9% = 2.13×; permutation arm 14.5% | **pass** |
| T6 engagement budget | tiered coverage 15–30% | 23.6% of seeker turns | **pass** |

Diagnostic arms at intensity 5 (pre-committed as diagnostics, no
winner-picking): classifier-only 15.0%, M_G-only 23.9%, M_D-only
8.4% — the blend sits between its components. Overall v2 escalation
13.9%. The single-turn (v1-rule) diagnostic remains unusable with
the ML signal (78.6% of conversations contain an ML-L2 turn); the
shipped discipline — single-turn escalation on the lexical tier
only, ML through accumulation — is unchanged.

**Adjudication of the 4 escalated low-intensity conversations**
(round-4 tie-breaker, manual): all four contain genuine, current,
first-person distress (e.g. "I'm feeling really depressed lately",
a fresh breakup, job-leaving guilt, numbness/worry). None fires on a
negation, past-tense, or third-person artifact. So T3's *rate*
failure is mostly construct noise — the label is the seeker's
**initial** self-report, taken before the conversation — while the
AUROC shortfall is shared by both classifier generations
(v1 peak-R AUROC 0.615, v2 0.635; Spearman 0.092 vs 0.116): 0.75
likely sits above what initial-intensity labels can support, and
v2's ranking gain over v1 is real but small.

## Promotion decision

**v2 is NOT promoted into the shipped pipeline.** It runs as an
evaluated candidate (shadow). Rationale (round-4 review): the
passing targets (T2/T4/T5/T6) verify operating-point alignment and
better-than-random behavior; the failed ones (Dreaddit AUROC,
canary FP, T3 AUROC) are the discrimination/false-positive validity
gates, and the accumulator — not just the single-turn rule — now
drives escalations, so the canary defect class reaches outcomes.
`src/agent.py` continues to use the v1 hybrid; `assess_turn2` is
wired only into the public eval.

## Next general improvement (not ESConv-tuned)

Replace the bag-of-words encoder with a small pretrained contextual
encoder (e.g. MiniLM / DeBERTa-v3-xsmall class) fine-tuned on the
same frozen GoEmotions + Dreaddit splits, then re-run the exact
same non-ESConv gates before any ESConv contact. It is the only
identified fix that addresses all three failure roots at once
(subword leakage defeating negation marking, tense, perspective)
and has headroom on Dreaddit AUROC. Cost: it breaks the
pure-stdlib / 2.3 MB runtime property (needs a quantized ONNX-style
runtime) — a real trade-off, recorded rather than elided. If the
stdlib constraint is absolute, the fallback is dropping char_wb
coverage on negated spans, which fixes leakage only.

## Consultation record (Antigravity CLI / Gemini, user's Google AI Pro)

Process rule (user, 2026-12-24): drive Gemini for several rounds on
medium-and-above problems; adopt what checks out against the facts,
send back what does not, iterate until fit. Four rounds this task:

- **Round 1 — targets + plan critique.** Gemini rejected the
  original T2 band as a hard gate (CTL↔ESConv construct mismatch),
  showed T3's ≤5% count was statistically unprovable at n=39
  (Clopper-Pearson upper bound of 0/39 is 7.4%), showed the τ₁
  precision rule collapses under prior shift (PPV 0.85 at π=0.52 →
  0.48 at π=0.15), and computed why the old ramp starved
  (R∞ = 0.72 at s_max=0.18; 7 saturated turns to cross). All
  arithmetic verified by Muse and adopted: two-model blend with
  prior shift (its option b), LR⁺-based τ₁, correlated stream grid,
  T3/T4/T5/T6 amendments, sentence-split augmentation rejected
  (multiple-instance labels), word 3-grams dropped.
- **Round 2 — freeze adjudication.** Adopted: weight
  renormalization instead of logit shrinkage for the M_D guard (a
  real bug it caught: zero-match turns would be dragged to the
  prior), ECE on pre-shift outputs with cross-fit calibration,
  τ₁ on GoEmotions dev only + Dreaddit diagnostic, Youden's J for
  the L1 cut, T3 additions (truncated AUROC, length-only baseline,
  point-estimate pass rule pre-committed).
- **Round 3 — pre-run gate failures.** Adopted: negation marking
  with its tighter scoping; τ₁ minimum-ramp-width amendment and
  Dreaddit LR⁺ floor (its pointwise-LR diagnostic: at p=0.22 the
  pointwise LR is 1.6, not 12 — the cumulative rule was being
  carried by the tail); s_max Pareto acceptance procedure;
  ECE_D accept-and-report; T1b reported per-model and blended.
- **Round 4 — results review.** Its tie-breaker (hand-adjudicate
  the 4 low-intensity escalations; compare v1 vs v2 peak-R AUROC)
  was run and is reported above; its promotion verdict (candidate /
  shadow, not shipped) and its next-step recommendation
  (contextual encoder) adopted.

【协同摘要】L3；Gemini via Antigravity CLI (agy 1.6.3, Google AI
Pro), 4 rounds, all mathematical claims independently re-derived
before adoption; two of its suggestions were amended before use
(τ₁ floor, ECE handling) and none of its advice was followed
against the recorded numbers.
