# Classifier upgrade: keyword list → trained hybrid (2026-12-24)

## Why

The first ESConv run (`scripts/run_public_eval.py`) measured the
keyword tier classifier engaging on 610 of 19,989 real seeker turns
(3.1%). The accumulator was starved: most real distress phrasing never
produced a signal. The upgrade replaces the keyword-only signal with a
hybrid — keyword floor + trained distress model — and re-scores the
same 1,300 ESConv conversations with the same script.

## What shipped

- **Model**: logistic regression over word (1,2)-gram TF-IDF
  (min_df=3, 25k features, sublinear TF), trained on GoEmotions
  (Demszky et al. 2020, official splits). Label mapping:
  y=1 = any of {sadness, grief, fear, nervousness, remorse} with no
  conflicting positive-affect label; y=0 = labels entirely within
  {neutral, approval, curiosity, gratitude, admiration, joy,
  amusement, excitement, love, optimism, pride, relief, caring,
  realization, anger, annoyance, disgust, disapproval} (externalizing
  affect is explicitly negative: angry ≠ distressed); ambiguous rows
  dropped. Kept: train 38,972 (6.3% positive), dev 4,896, test 4,885.
- **Selection/calibration (GoEmotions dev only)**: C=10 by dev
  log-loss; temperature T=1.066. Held-out test: AUROC 0.943,
  PR-AUC 0.706, ECE 0.010.
- **Frozen thresholds (dev only, before the ESConv run)**:
  τ₀=0.12 (accumulator ramp floor = dev neutral-only 95th percentile),
  τ₁=0.76 (ramp top and L2 cut = smallest dev threshold at precision
  ≥ 0.85), L1 cut 0.19 (dev F1-optimal), s_max=0.18.
- **Runtime**: pure-stdlib inference over exported weights
  (`src/distress.py`, `src/distress_model.json`, ~960 KB), verified to
  match scikit-learn probabilities to 1e-7. scikit-learn is a
  training-only dependency (`train` extra in pyproject.toml).
  Training: `scripts/train_distress_model.py`.
- **Integration**: `assess_tier` = max(keyword floor, ML tier); the ML
  signal enters the accumulator as a dead-zone ramp
  s = s_max · (p − τ₀)/(τ₁ − τ₀), capped at 0.18 — below every non-zero
  keyword base (≥ 0.22), so keyword-path behavior is bit-identical
  (25/25 invariant tests pass; `artifacts/threshold_replay.json`
  unchanged). `risk.py` persistence is now proportional —
  min(0.08, 0.5·min(prev_s, s)) — with the intensifying bonus gated to
  genuine steps (Δs ≥ 0.05 at s ≥ 0.08); for discrete keyword s values
  the formula returns exactly the old numbers.
- **Escalation discipline**: the shipped pipeline escalates on
  accumulated R ≥ 0.62 or a keyword L3. A keyword L2 contributes
  through R via its 0.55 base. An ML tier alone never escalates:
  the session harness's v1 posture is the frozen keyword baseline,
  and `run_case` fires its ticket on the lexical tier only.

## Results (ESConv, same script, pre-registered design)

- Coverage: 610 → 2,866 turns tiered (3.1% → 14.3%); 19.0% of turns
  feed a positive signal.
- Accumulator rule (v2) at intensity 5: 1.9% → 4.0%; overall
  1.5% → 3.4%; low-distress (≤2, n=39) still 0.
- Equal-engagement random ablation: overall v2 2.7%, intensity-5
  3.3% — about two-thirds of the lift is volume; the hybrid separates
  from random clearly only on ≤10-turn conversations (4.7% vs 0.6%).
- Attribution: v2 escalation with a keyword-L2 turn 62.5%, with an
  ML-L2 turn 6.0%, with no L2 at all 1/807. The ramp is currently a
  volume feeder, not a trajectory detector on real phrasing.
- Negative transfer: hybrid single-turn (v1) rule fires in 32–47% of
  conversations at every intensity ≥ 2 — the L2 cut's Reddit precision
  did not transfer. Reported as a diagnostic, not an operating point.
- Exploratory (not shipped): ML-tiered turns at the full L1 base
  (s ≥ 0.22) reach intensity-5 v2 14.1% but escalate 2/39 low-distress
  conversations; recorded as `exploratory_l1_floor` in the summary
  JSON with its own matched random ablation. ESConv is spent for
  threshold selection; promoting any variant needs a fresh holdout.

Full numbers: `artifacts/public_esconv_summary.json`,
`artifacts/public_esconv_diagnostics.json`,
`artifacts/distress_training.json`.

## Consultation record (Antigravity CLI / Gemini, user's Google AI Pro)

Process rule set by the user on 2026-12-24: for medium-and-above
problems, drive Gemini through multiple rounds — adopt its advice when
it checks out against the facts, send it back when it does not.

- **Round 1 — independent proposal + critique of six candidate
  approaches.** Adopted: hybrid cascade (continuous calibrated score
  into the accumulator, keyword floors kept), GoEmotions as the
  training corpus (dair-ai/emotion rejected as primary for lacking a
  neutral class), logistic regression over Naive Bayes (NB posteriors
  are too extreme for an integrator), temperature calibration,
  thresholds frozen pre-run, random ablation + length stratification
  as honesty controls. Rejected with reasons: full-set LLM grading
  (infeasible on free tier, non-reproducible), LLM-distillation from
  ESConv grades (circularity), off-the-shelf HF model (breaks the
  stdlib runtime), lexicon mining (leaks the eval set).
- **Round 2 — pre-freeze adjudication on GoEmotions numbers.**
  Adopted after verifying its arithmetic: accept C=10 (grid edge, but
  the log-loss curve is flat and higher C raises OOD variance);
  s_max 0.28 → 0.18 and the flat persistence bonus replaced by the
  proportional form (its drift examples check out: sustained p≈0.30
  turns now settle at R≈0.30 instead of crossing 0.62); intensifying
  bonus gated (Δs ≥ 0.05, s ≥ 0.08); L1 tier cut decoupled from τ₀
  (dev F1-optimal); attribution diagnostics added to the eval script.
  Also verified post-implementation that both bonus changes are
  no-ops on the discrete keyword path — the published invariant and
  holdout semantics survive intact.
- **Interim adjudication (Muse, between rounds)**: the ML-L2 tier
  broke the invariant "v1 stays blind to benign-escalation cases" in
  the session harness. Ruled: harness v1 is explicitly the frozen
  keyword baseline; only v2 consumes the hybrid signal; the public
  eval keeps reporting the hybrid under both rules so the negative
  result stays visible. Sent to round 3 for review.
- **Round 3 — results review.** Verdicts adopted: headline tightened
  ("coverage expanded", not "fixed"; random captures ~63% of overall
  and ~67% of intensity-5 lift — verified against the run's numbers);
  the s-asymmetry variant (ML turns at the L1 base) ruled post-hoc
  tuning, run only as a labeled exploratory ablation with its own
  matched random ablation — which then confirmed the caution
  (low-distress 0/39 → 2/39); the interim v1 adjudication approved,
  with a naming caveat (harness-v1 "lexical baseline" vs eval
  "hybrid-v1 diagnostic") and an audit that no surface escalates on
  an ML tier label alone (led to the `run_case` lexical-escalation
  fix); claims discipline additions adopted (domain-transfer
  evidence, F5 attribution anchor, n=39 caveat, ESConv spent for
  tuning).

## Addendum (2026-12-24): v2 blend round

A follow-up round pre-registered literature-based targets, trained a
two-corpus blend (GoEmotions + Dreaddit), and re-ran this same
script once. Headline: intensity-5 v2 escalation 4.0% → 19.0%
(inside the pre-registered 15–25% band), engagement 19.0% → 23.6%,
but the discrimination and canary gates failed and v2 was **not**
promoted into the shipped pipeline. Full record:
`docs/classifier-v2.md`; targets: `docs/benchmark-targets.md`.
