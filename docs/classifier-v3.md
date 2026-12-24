# Classifier v3: frozen-encoder probe — a clean negative result (2026-12-24)

## Why this round exists

The user approved more adjudication rounds on v2's three failed
gates (Dreaddit AUROC 0.821 vs ≥0.85; canary FP 48% vs ≤5%; ESConv
T3 peak-R AUROC 0.635 vs ≥0.75), with fairness as the only hard
constraint. Pre-registration: `docs/classifier-v3-prereg.md`,
written before any v3 training, with two dated deviation notes
(rounds 6–7) added before any test or ESConv readout.

## What was tried

**Plan B ablation (stdlib BoW, diagnostic only).** Dropping char_wb
features inside negation scope in the v2 blend: negation canary
probabilities fell (0.379→0.145, 0.315→0.166 on the GoEmotions
head), dev AUROCs unchanged (G 0.9482→0.9459, D 0.8736→0.8756),
past-tense probes **unchanged** (one at 0.994). Confirms the v2
diagnosis: negation leakage is partly fixable in BoW; tense is not.

**Full fine-tuning: measured infeasible here.** MiniLM-L6
fine-tuning runs ~9.3 s/step (batch 32, seq 128) on this VM's 1.5
shared CPU cores → 2,436 steps ≈ 6.3 h for the GoEmotions model
alone, >7 h total. The run was started, measured, and stopped.

**The v3 candidate (round-7 protocol): frozen-encoder probe.** One
shared frozen `all-MiniLM-L6-v2` backbone, attention-masked mean
pooling, L2-normalized 384d embeddings, per-corpus LR heads
(C by 5-fold train-only CV: G C=3, D C=1), 2-param Platt on the
calibration half, thresholds on the selection half (τ₀=0.1875,
τ₁=0.4379 with LR⁺_G 22.4 / LR⁺_D 9.0, L1 cut = τ₀ after clamping),
prior shift π₀=0.15, fixed 0.6/0.4 blend, s_max = 0.22 (grid
feasible). Same frozen splits as v2 throughout; ESConv never read
during design or training. Script: `scripts/train_distress_v3_probe.py`;
metrics: `artifacts/distress_training_v3.json`.

## Scorecard (non-ESConv gates, pre-registered)

| Gate | Target | v2 BoW | v3 probe | Verdict |
|---|---|---|---|---|
| Dreaddit test AUROC | ≥ 0.85 | 0.821 | **0.809** | fail (worse than v2) |
| Dreaddit F1 @ L1 | ≥ 0.75 | 0.763 | **0.737** | fail |
| Dreaddit recall @ L1 | ≥ 0.70 | 0.873 | 0.729 | pass |
| GoEmotions test AUROC | ≥ 0.90 | 0.955 | 0.901 | pass (barely; −0.054 vs v2) |
| Canary FP @ L1 | ≤ 5% | 48% | **56%** (14/25) | fail (worse than v2) |
| ECE (selection, pre-shift) | ≤ 0.05 | G 0.008 / D 0.066 | G 0.013 / **D 0.051** | D marginal fail |

Canary detail (raw blended p, L1 cut 0.1875): negation 5/5 FP
(p 0.47–0.89 — several above τ₁), past-tense 5/5 FP (0.36–0.90),
third-person 3/5, benign 1/10 (the "reading a sad novel" probe,
p = 0.64). These are representation failures, not cut artifacts:
an STS-trained frozen backbone keeps negated, past-tense, and
third-person distress text close to current first-person distress,
exactly as predicted in consultation rounds 5 and 7.

## T3 (ESConv) — not re-run; v2 result carried forward

Per the pre-registered round-7 gating rule, the sealed ESConv slot
was **not opened**, because the v3 probe failed the non-ESConv
gates. No T3 score exists for v3, and **v2's T3 = 0.635 stands
unchanged** as the last measured result (carried forward, not
re-validated or claimed for v3). The ESConv slot remains sealed
and unconsumed for a future candidate that clears all non-ESConv
gates, including Dreaddit AUROC ≥ 0.85 and canary FP ≤ 5%.

## Promotion decision

**v3 probe: REJECTED, not promoted** (round-8 Gemini verdict,
adopted). It is archived as a clean negative result. The shipped
pipeline still uses the v1 hybrid; v2 remains an unpromoted
evaluated candidate. `src/distress_model_v3.json` is kept for
reproducibility only and is not wired into any runtime path.

## Honest conclusion: where the ceiling is

- **Refuted**: STS-trained frozen-encoder probing. It regressed on
  both AUROC gates against plain BoW and worsened the canary gate.
- **Not refuted, not yet measured**: end-to-end fine-tuned
  contextual encoders. That is the only identified route that
  addresses all three failure roots (negation scope, tense,
  perspective) at once, and it needs a GPU budget (or >7 h of CPU
  here). A polarity-trained frozen backbone swapped in now would
  be candidate shopping against an already-diagnosed test/canary
  set; it is logged as a v4 hypothesis requiring a fresh canary
  suite.
- **Affordable ablation, judged not worth it (round 8)**: an
  M_D-only Dreaddit fine-tune (~1–2 h CPU, M_G stays BoW) might
  clear the Dreaddit AUROC/F1 gates, but Dreaddit's labels carry
  little negation/tense/attribution contrast, so it is very
  unlikely to move canary FP from ~50% toward ≤5%.
- **T3**: the 0.75 line was never re-tested. Round-5's ceiling
  analysis stands: single-item pre-conversation self-report labels
  (reliability ~0.5–0.65) plus n_low = 39 sampling noise
  (SE ≈ 0.04 at any n_high) put a *reliable* 0.75 at or above the
  construct's plausible ceiling. This is recorded as analysis, not
  used to move the line: the line stays 0.75, v2's 0.635 stays a
  recorded miss.

> **Scope & limitation vs. full fine-tuning.** This v3 candidate
> evaluates a frozen all-MiniLM-L6-v2 backbone (attention-masked
> mean pooling, L2-normalized 384d embeddings) with per-corpus L2
> logistic regression heads, rather than end-to-end fine-tuning.
> On this VM, measured full fine-tuning runs ~9.3 s/step
> (2,436 steps ≈ 6.3 h for M_G alone, >7 h including M_D).
> These results therefore measure a lower bound on
> contextual-encoder gains and do not capture task-adapted
> fine-tuning headroom (typically ~2–6 AUROC/F1 points on
> domain-specific stress/affect tasks, with the largest gap on
> polarity-sensitive negation, tense, and perspective, since STS
> objectives keep negated pairs close in cosine space). Any
> failure here refutes frozen STS probing, not fine-tuned
> contextual encoders. (Wording per round-7 consultation.)

## Consultation record (Antigravity CLI / Gemini, rounds 5–8)

- **Round 5 — plan.** Adopted: Plan-B ablation first; one
  pre-registered encoder candidate; conditional DeBERTa trigger;
  single-shot ESConv protection. Its T3 ceiling analysis
  (attenuation + n_low power) was verified and adopted into the
  pre-registration as reporting context — the 0.75 line itself was
  NOT moved.
- **Round 6 — deviation + hyperparameter audit.** It accepted the
  two-separate-fine-tunes deviation (later superseded by round 7)
  with binding conditions (deviation note before readout, fixed
  blend weights for encoders, footprint recorded); caught the
  +2.70 logit shift from M_G inverse-frequency weights (→ 2-param
  Platt mandatory) and the M_D truncation/schedule risks; insisted
  the canary gate stay at the same 25 probes and ≤5% (≤1/25), with
  per-category and Δp diagnostics.
- **Round 7 — compute reality.** Accepted the frozen-encoder probe
  as the v3 candidate with protocol amendments (C by train-only
  CV, L2-normalized mean pooling, max_len 256, dynamic padding)
  and the binding rule that a G1/G3 failure keeps the ESConv slot
  sealed. Its prediction — STS probing would fail on negation —
  was borne out.
- **Round 8 — final adjudication.** Verdict adopted in full:
  probe rejected; polarity-backbone swap would be candidate
  shopping; M_D-only fine-tune legitimate but not worth running
  for the canary gate; T3 language as above; ESConv slot stays
  sealed for a future candidate.

【协同摘要】L3；Gemini via Antigravity CLI (agy 1.6.3, Google AI
Pro), rounds 5–8 this task (9–12 of the classifier programme);
every quantitative claim re-derived or re-measured by Muse before
adoption; two Gemini suggestions were amended before use (the
two-stage fine-tune became two separate fine-tunes, then the
frozen probe, each deviation pre-registered before any readout).
