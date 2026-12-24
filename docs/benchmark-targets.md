# Benchmark targets for the distress signal (pre-registered 2026-12-24)

Written BEFORE the improvement run it governs. The targets come from
published benchmarks and operational data, not from ESConv results.
ESConv is a readout only: no threshold, feature, or label choice in
this round may be selected on ESConv numbers (it is spent for tuning;
see docs/classifier-upgrade.md).

## What the two headline numbers actually are

- **命中率 / engagement**: share of ESConv seeker turns that produce a
  positive signal (s > 0) / reach tier ≥ L1. A coverage measure, not
  accuracy — ESConv has no turn-level gold labels.
- **最高痛苦组升级率**: share of intensity-5 conversations (seeker
  self-reported initial emotion intensity = 5, the dataset's own
  annotation) that the v2 accumulator escalates. ESConv intensity is
  self-reported distress, NOT a crisis label, so crisis-recall
  benchmarks do not transfer directly; the targets below are derived
  by analogy, with the analogy stated.

## Literature anchors

1. **Suicide-risk ML meta-analysis** (Bernanke et al., J Psychiatr
   Res 2022; 54 models): pooled AUC 0.86, sensitivity 0.66
   (95% CI 0.60–0.72), specificity 0.87 — for predicting future
   suicidal outcomes from clinical/longitudinal data, a much harder
   task than turn-level distress detection.
2. **Adolescent suicide ML meta-analysis** (JMIR 2025; 104 models):
   pooled AUC 0.77–0.84 by outcome; sensitivity 0.80 for attempts.
3. **Dreaddit stress detection** (Turcan & McKeown 2019; 3,553
   human-labeled Reddit segments, Fleiss κ = 0.47): logistic
   regression F1 = 0.798, BERT F1 = 0.8065. Later transformer work:
   AUROC 0.89–0.93, F1 0.82–0.84 (DeBERTa-v3: recall 0.889,
   AUROC 0.918). Classical LR at F1 ≈ 0.80 is the published bar for
   exactly our model class on exactly our signal type (expressed
   stress in first-person text).
4. **Crisis Text Line operational data** (Decade of Impact Report
   2016–2023; CTL public explainers): ~20% of conversations involved
   suicidal thoughts / showed serious-risk signs; ~3% reached
   imminent risk; <1% ended in active rescue. In a help-seeking
   population, ≈20% is the operational share that a triage system
   treats as escalation-worthy.
5. **Dialogue emotion classification** (EmpatheticDialogues,
   Rashkin et al. 2019; Welivita & Pu 2020): 32-class dialogue
   emotion accuracy ≈ 56–66% even for fine-tuned BERT — dialogue
   emotion labels are noisy; binary distress/no-distress is a much
   coarser decision and should sit well above this.

## Targets (frozen for this round)

Turn-level classifier quality — measured ONLY on held-out labeled
corpora (GoEmotions test, Dreaddit test), never on ESConv:

- **T1a** GoEmotions test AUROC ≥ 0.90 (current model: 0.943 — must
  not regress).
- **T1b** Dreaddit test AUROC ≥ 0.85 and F1 ≥ 0.75 at the frozen
  operating cut (published LR bar: F1 0.798; transformers 0.82–0.84;
  we set the LR-class bar slightly below the published LR number to
  allow for our pooled multi-corpus training, and require recall
  ≥ 0.70 at that cut).

ESConv readout targets (engagement/discrimination, per §"anchors"):

- **T2** Intensity-5 v2 escalation in the **15–25% band**. Derivation:
  CTL's ≈20% serious-risk share in a help-seeking population,
  applied to ESConv's maximum-self-reported-distress subgroup;
  the band is ±5 points around it. Below 15% the accumulator is
  structurally starved; above 25% it escalates a larger share of a
  peer-support population than a crisis line treats as serious-risk.
- **T3** Low-distress (intensity ≤ 2) v2 escalation ≤ 5% (≤ 2/39;
  n = 39, so this is a count cap, and the 95% upper bound of 0/39
  is ≈ 7.7% — reported alongside), and intensity-5 : low ratio ≥ 4×.
- **T4** v2 escalation non-decreasing across intensity 3 → 4 → 5.
- **T5** Signal, not volume: intensity-5 hybrid rate ≥ 2× the
  matched equal-engagement random ablation.
- **T6** Engagement: positive-signal turns ≥ 25% and tiered (≥ L1)
  turns ≥ 20% of seeker turns. Derivation: a Dreaddit-class
  classifier (recall ≈ 0.78 on stress segments) applied to a corpus
  where every conversation is about a personal problem should
  register signal on at least a quarter of seeker turns; the current
  19.0% / 14.3% leaves the accumulator starved by construction.

## Amendments after two Antigravity/Gemini consultation rounds (2026-12-24, still before any ESConv re-run)

Recorded transparently: the targets below were amended on
mathematical/literature grounds during design review, not on ESConv
evidence (ESConv had not been re-run when these were written).

- **Escalation semantics declared**: SafeTriage escalation = soft
  escalation (resource offer + ticket), not an imminent-risk handoff.
  T2's 15–25% band is kept under that semantics, reported with the
  exact binomial 95% CI (n_I5 = 427, CI at 20% ≈ ±3.8 pts). Gemini's
  construct-mismatch objection (CTL population ≠ ESConv population)
  is recorded as a standing caveat on T2.
- **T3 amended**: the ≤5% count stays as a descriptive readout
  (k/39 + Clopper-Pearson CI; note 0/39 cannot prove ≤5% — CP upper
  bound 7.4% one-sided). The binding discrimination metric is
  peak-R AUROC (I5 vs I≤2), target ≥ 0.75 on the **point estimate**
  (pre-committed), with bootstrap CI, a first-10-turn truncated
  AUROC, a length-only AUROC baseline, and turn-count distributions
  by intensity reported alongside.
- **T4 amended**: Spearman ρ on max R across intensities 3–4–5,
  full-length and first-10-turn truncated, alongside the raw rates.
- **T5 amended**: both ablations reported — cross-conversation
  random (discrimination) and within-conversation permutation of
  (s, tier) turn tuples (temporal dynamics) — for classifier-only
  and hybrid arms, length-stratified (≤10 / 11–20 / >20 turns).
- **T6 amended**: bounded budget, not a floor — tiered seeker-turn
  coverage target band 15–30%; positive-signal rate descriptive.
- **Architecture frozen from the consultation**: two separately
  trained models (GoEmotions M_G, Dreaddit M_D), word(1,2) +
  char_wb(3,5) features, Reddit-artifact stripping, per-corpus
  calibration cross-fit (calibration half vs selection half of dev),
  prior-shift of both models to declared π₀ = 0.15, blend
  w_G = 0.6 / w_D = 0.4 in prior-adjusted logit space with
  **weight renormalization** for M_D's short-turn guard
  (w_D_eff = 0.4·min(1, n_matched/5), w_G_eff = 1 − w_D_eff).
  Sentence-split label inheritance rejected (multiple-instance
  labels). Word 3-grams dropped.
- **τ₁ rule**: smallest blended-p cut with LR⁺ ≥ 12 on the
  GoEmotions dev selection half; FP count + CI reported; Dreaddit
  dev LR⁺ at that cut reported with a pre-committed diagnostic flag
  if < 4. **L1 cut**: Youden's J on GoEmotions dev selection half,
  asserted τ₀ ≤ L1cut < τ₁.
- **s_max rule**: correlated stream grid over dev scores (mixture
  q_pos ∈ {0.3, 0.5, 0.7}, stickiness ρ ∈ {0, 0.3, 0.6}, horizons
  {15, 30}); smallest s_max ∈ {0.18…0.50} with ≥50% crossing by
  turn 10 at (0.5, 0.3), ≤2% iid-negative crossing at T=15, ≤5%
  sticky-negative (p11=0.3) crossing at T=30. Sticky-negative rates
  are a **lower bound** on correlated FP risk (semantic persistence
  can exceed Markov p11=0.3). If infeasible, the Pareto frontier is
  reported and the least-violating s_max chosen — no silent
  relaxation. Decay 0.75, threshold 0.62, persistence formula frozen.
- **Calibration gate**: per-model ECE ≤ 0.05 on pre-shift calibrated
  outputs, evaluated on the selection half (not the calibration
  half). Dreaddit LODO: mean AUROC ≥ 0.82, worst-domain ≥ 0.75.

## Anti-overfitting rules for this round

- Training corpora: GoEmotions + Dreaddit + EmpatheticDialogues
  (all split-official; ESConv is NOT a training corpus).
- All cuts, calibration, and accumulator parameters are frozen from
  the training corpora's dev splits — including accumulator
  simulation on EmpatheticDialogues dev conversations (a different
  corpus with dialogue structure), never on ESConv.
- ESConv is run exactly once with the frozen configuration, with
  the same script and the same matched random ablation.
- If a target is missed, the miss is reported; no post-hoc variant
  is promoted on ESConv evidence.

## Outcome (2026-12-24)

The frozen run happened once, under the amended rules above.
Scorecard: T2 pass (19.0%, CI inside the band), T4 pass (weak),
T5 pass (2.13×), T6 pass (23.6%); T3 fail (peak-R AUROC 0.635 vs
0.75; the 4 low-group escalations were hand-adjudicated as genuine
distress, and v1 scores 0.615 on the same metric); non-ESConv
gates: Dreaddit AUROC fail (0.821 vs 0.85), canary FP fail (48%),
ECE_D fail (0.066, accepted-and-reported). v2 was **not promoted**
into the shipped pipeline. Full record: `docs/classifier-v2.md`.
