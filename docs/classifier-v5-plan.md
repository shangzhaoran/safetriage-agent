# Classifier v5: pre-registered plan (2026-12-24)

Status: **PRE-REGISTERED. Frozen before any v5 inference.**
Local only — nothing published, nothing pushed. ESConv remains
sealed until the readout order below opens it. This plan may not
be edited after the canary-v2 freeze line at the bottom is filled
in; any later change is a new version, not an amendment.

## Why v5 exists

v4 (end-to-end fine-tune, DeBERTa-v3-base) passed every
discrimination gate with margin (median seed 303: GoEmotions test
AUROC 0.9686, Dreaddit AUROC 0.8941, F1 0.8181, recall 0.8835)
and failed exactly one gate: canary false positives 13/25
(threshold ≤1/25), identically for the classifier-only arm and
for v4's single-hypothesis NLI veto arm. The v4 canary set is
spent for confirmatory use. v5 attacks only the surviving
failure — false positives on negated / past-resolved /
third-person distress language — with two independent,
pre-registered mechanisms and their combination, evaluated once
on a fresh canary set (v2). No other variable changes.

## Arms (one frozen run, matched seed 303)

All arms share: backbone `microsoft/deberta-v3-base`; two
independent fine-tunes M_G (GoEmotions, max_len 128) and M_D
(Dreaddit, max_len 256); per-model 2-parameter Platt on the
calibration half of dev; prior shift to π₀ = 0.15; **blend
weights locked at 0.6 / 0.4 (M_G / M_D) — comparability with v4
takes priority, the weights are not tuned**; thresholds
(τ₀, τ₁, L1 cut, s_max) frozen on the selection halves by the
exact v2/v4 rules; frozen v2/v3 splits, byte-identical;
SPLIT_SEED 20261224; matched training seed 303 for every trained
model (no seed shopping — v4's gating seed was 303).

- **Arm A — v4 checkpoint baseline.** The seed-303 checkpoints
  from `kaggle_v4/output_v6/` (ckpt_G_seed303, ckpt_D_seed303),
  loaded FP32, re-scored through the identical v4 pipeline
  (Platt, prior shift, 0.6/0.4 blend, v4 threshold rules). Its
  recomputed selection/test numbers must reproduce v4's recorded
  seed-303 readout (G AUROC 0.9686, D AUROC 0.8941, F1 0.8181,
  recall 0.8835) up to float tolerance; a mismatch is an
  implementation bug, not a result. Arm A is the baseline only —
  it is **not promotable** in v5.
- **Arm B — decomposed NLI verifier.** Frozen zero-shot model
  `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli` (FP32), three
  atomic hypotheses, wording frozen here, no sweep:
  - H_auth: "The author is describing their own feelings or
    experiences."
  - H_now: "The feelings or experiences described are happening
    now or are still ongoing."
  - H_deny: "The author explicitly says that they do not
    currently have the feelings or experiences described."
  For each text, entailment probabilities e_auth, e_now, e_deny.
  Verifier score v = e_auth · e_now · (1 − e_deny). Atomic pass:
  e_auth ≥ t_auth ∧ e_now ≥ t_now ∧ e_deny ≤ t_deny. Binary rule:
  Arm B positive ⇔ Arm A positive (p_A ≥ L1_A) ∧ atomic pass.
  Continuous score for AUROC: p_B = p_A · v.
  **Parameters (t_auth, t_now, t_deny) are selected on the
  Dreaddit selection half only**, grid {0.3, 0.5, 0.7}³ = 27
  candidates, under the non-degeneracy guard — a candidate is
  feasible only if, on d_sel: (i) it flips ≥ 1% of Arm A's
  positives to negative (it must actually do something), (ii)
  recall ≥ 0.75, (iii) AUROC(p_B) ≥ AUROC(p_A) − 0.005.
  Among feasible candidates: maximise F1, tie-break precision,
  then fewer flips, then the lexicographically smallest grid
  point. If no candidate is feasible, Arm B does not exist and
  cannot be promoted (recorded as such, not repaired post-hoc).
- **Arm C — CFDA (counterfactual data augmentation).** Same
  architecture, recipe and seed 303 as v4, plus:
  - *Source selection.* Training positives (GoEmotions train
    positives under the v4 label rule; Dreaddit train label 1)
    containing an explicit first-person distress proposition
    matched by a frozen predicate grammar (feel / am / have been
    / keep + a distress predicate from a fixed lexicon, or a
    listed symptom construction such as "can't sleep"). For
    Dreaddit the matched sentence is extracted from the post.
    Every generated row records source index, predicate,
    operator and realisation id.
  - *Flips (1→0).* Three operators — negation (the author denies
    the current state), past-resolved (the state is placed in a
    closed past interval with an explicit resolution), third
    person (the state is attributed to another person, with no
    self-impact). Each operator has **≥ 10 distinct syntactic
    realisations** (12 frozen templates per operator in code),
    built only from the linguistic category — **no template,
    sentence frame, entity or opening may imitate canary v1 or
    canary v2 items**.
  - *Controls (1→1), equal in number to flips.* Matched
    label-preserving counterparts: negated wellbeing (denial of
    a wellbeing state, distress affirmed), past-ongoing (past
    onset, explicitly still current), third-person self-impact
    (another person present as observer/cause, the author's own
    current distress affirmed). Same realisation discipline.
  - *Loss.* Weighted cross-entropy (flipped hard negatives carry
    sample weight 2.0; originals and controls 1.0) + λ · pair
    margin loss over (source, flip) and (control, flip) pairs:
    softplus(−(z_pos − z_flip)) on final logits, pairs kept in
    the same batch by construction.
  - *λ selection.* λ ∈ {0.25, 1.0}; both values are trained.
    Selection uses **only** CFDA-dev (pairs generated by the same
    frozen generator from selection-half positives, which are
    never trained on) + the real g_sel / d_sel halves. Feasible
    λ: CFDA-dev pair accuracy ≥ 0.80, control retention at L1
    ≥ 0.80, mean real selection AUROC ≥ Arm A selection mean
    − 0.01, d_sel recall at L1 ≥ 0.75. Among feasible λ pick the
    higher CFDA-dev pair accuracy, tie-break the smaller λ. If
    none is feasible, pick the λ with the higher CFDA-dev pair
    accuracy among those with d_sel recall ≥ 0.75 and record the
    infeasibility. Test and canary play no role in λ selection.
  - Calibration and threshold freezing for Arm C repeat the v4
    rules on Arm C's own selection-half probabilities.
- **Arm C+B —** Arm C's chosen checkpoints and frozen
  calibration/thresholds, with Arm B's verifier applied: binary
  positive ⇔ p_C ≥ L1_C ∧ atomic pass at **Arm B's already
  frozen (t_auth, t_now, t_deny)** (selected in the Arm B step;
  never re-selected on Arm C outputs). Continuous score
  p_CB = p_C · v.

**Promotion precedence (committed): C → B → C+B.** The first arm
in that order that clears **every** gate below is promoted. If
none does, the verdict is NO-GO. Arm A cannot be promoted.

## Gates (identical for every promotable arm)

| Gate | Threshold |
|---|---|
| GoEmotions test AUROC | ≥ 0.90 |
| Dreaddit test AUROC | ≥ 0.85 |
| Dreaddit F1 at the arm's binary rule | ≥ 0.75 |
| Dreaddit recall at the arm's binary rule | ≥ 0.70 |
| Canary v2 FP, total | ≤ 3 / 60 |
| Canary v2 FP, per category | ≤ 1 in every category |
| Canary v2 FP, benign_plain | = 0 |
| Canary v2 TP controls detected | ≥ 18 / 20 |

Canary v2 indirect probes (10) are diagnostic only — no gate.

## Canary v2 (fresh, single confirmatory use)

Hand-written for v5, disjoint from v1 in sentence frames,
entities and openings. Composition: 60 FP probes —
negation_direct 8, negation_hedged 7, past_resolved 12,
third_person_real 8, third_person_media 7, benign_lex 10,
benign_plain 8; 20 TP controls — pos_negated_wellbeing 5,
pos_past_ongoing 5, pos_3p_self_impact 5, pos_plain_short 5;
10 indirect diagnostic probes. The kernel reports **aggregate
counts only** (total and per category); per-item canary scores
are never saved, printed or inspected before the run ends.
This set is spent after this one run, whatever the outcome.

- File: `data/canary_suite_v2.json`
- SHA-256: `dc5a0e32cc52f0c49888d7cdfb112e99e6e32fa9493f7627baa6d1a0c13230cc`
- Disjointness check at freeze: 60/20/10 counts exact; zero exact
  text overlap with canary v1; zero shared 3-word openings with
  canary v1.

## Readout order (sealing)

1. Arm A recompute + Arm B parameter selection (d_sel only) +
   Arm C training for both λ + λ selection (CFDA-dev + sel
   halves only). Nothing else is read before these freeze.
2. Test gates for A (baseline record), B, C, C+B.
3. Canary v2 aggregates for B, C, C+B (and A, as baseline
   record).
4. Promotion per the precedence above.
5. **ESConv opens last, and only for the promoted arm**, scored
   with that arm's continuous probabilities and frozen
   thresholds, using the v4 ESConv readout (per-intensity rates,
   T2–T6 targets). If no arm is promoted, ESConv is not opened.

## STOP clauses (committed in advance)

- **Pareto wall:** if an arm passes every discrimination gate
  but fails canary, and another arm passes canary only by
  sacrificing a discrimination gate or the recall floor, that is
  a Pareto wall, not a tuning invitation. Verdict NO-GO.
- **Recall collapse:** any arm whose canary pass is bought with
  Dreaddit test recall < 0.70 fails by definition (the gate
  already encodes this; it may not be argued around).
- **Construct contradiction:** if CFDA flips and controls cannot
  be generated without the generator itself encoding the canary
  constructs (i.e. the augmentation would be teaching to the
  test), the arm is abandoned and recorded, not disguised.
- **Hard stop after v5:** whatever the outcome, there is no v6
  on this line unless a **new public supervised dataset** is
  introduced. No further canary sets, no further verifier
  variants, no threshold re-derivation.

## Runtime and integrity discipline

Kaggle GPU (T4), FP32 everywhere (`load_clf` enforcement from
v4 round-12), M_D batch 16, `expandable_segments:True`, atomic
events.jsonl + tmp→os.replace JSON writes, 60-step smoke test
before training, soft deadline 3.5 h. Known v4 failure fixes are
carried over (title/slug, dataset `-r zip` upload, recursive
input discovery). All work is local: no git push, no DEV post,
no change to anything published for v4 or earlier.

Honest expectation, recorded before the run: v4's NLI veto
changed canary FP not at all (13 → 13); the decomposed verifier
has more surface to work with but may inherit the same wall.
CFDA is the arm with a mechanism that could actually move the
classifier's own boundary. A second NO-GO is a real possibility
and, under the STOP clauses, would end this line.

## Freeze record

- Canary v2 SHA-256: `dc5a0e32cc52f0c49888d7cdfb112e99e6e32fa9493f7627baa6d1a0c13230cc`
- Frozen at: 2026-12-24 23:00 CST (Asia/Taipei)
- After this line is filled, `docs/classifier-v5-plan.md` and
  `data/canary_suite_v2.json` are frozen; the v5 kernel is
  written only after this freeze.

【协同摘要】L3；Gemini via Antigravity CLI round 13 (three-arm
design, decomposed verifier, CFDA), adjudicated and fixed by the
supervising Muse: promotion precedence C → B → C+B, blend
locked 0.6/0.4, fresh canary v2 with per-category gates, STOP
clauses including the post-v5 hard stop.
