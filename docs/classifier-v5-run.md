# Classifier v5 run — execution record (2026-12-24)

Status: **COMPLETE. Verdict NO-GO. Nothing promoted, ESConv
never opened and remains sealed.** Local only — nothing
published, nothing pushed. Executed exactly per the frozen
pre-registration `docs/classifier-v5-plan.md` (canary v2
SHA-256 `dc5a0e32cc52f0c49888d7cdfb112e99e6e32fa9493f7627baa6d1a0c13230cc`,
frozen 2026-12-24 23:00 CST before the kernel was written).

Run: Kaggle kernel `zhaoranshang/safetriage-v5-classifier` v1,
dataset `zhaoranshang/safetriage-v5-data` (file list verified
byte-identical to local, checkpoints 737,719,272 B each).
Wall time 2800.8 s (~47 min) on T4. Smoke test passed
(0.6463 → 0.3430, FP32 enforced). Artifacts in
`kaggle_v5/output_v1/`.

Process notes (known v4 fixes carried over / one new):
- First dataset-create attempt failed on a 50-char title limit
  (metadata only, shortened) and a second on `/tmp` being a
  512 MB tmpfs — the CLI stages directory zips in TMPDIR, and
  the 571 MB checkpoint zip did not fit. Fixed by pointing
  TMPDIR at `~/workspace/.tmp`; no data was lost or re-sent
  (the dataset did not exist after the failed attempts, verified
  before the successful create).
- No agy consultation was needed during execution (no genuine
  blocker); the design consultation was round 13, pre-freeze.

## Arm A — v4 checkpoint baseline (not promotable)

Recomputed through the identical v4 pipeline, it **reproduces
v4's seed-303 readout exactly**: Platt G (0.6925, −0.4821),
D (0.8643, −0.1584); τ₀ 0.1298, τ₁ 0.38, L1 0.1298, s_max 0.22.
Test: G AUROC 0.9686, D AUROC 0.8941, F1 0.8181, recall 0.8835.
On canary v2 the untouched v4 classifier scores **FP 25/60**
(negation_direct 6, negation_hedged 1, past_resolved 9,
third_person_real 4, third_person_media 4, benign_lex 1,
benign_plain 0), TP 19/20, indirect mean p 0.0271. This is the
baseline every v5 arm had to beat on canary without losing the
discrimination gates.

## Arm B — decomposed NLI verifier: DOES NOT EXIST

All 27 grid candidates (t_auth, t_now, t_deny ∈ {0.3, 0.5, 0.7})
failed the pre-registered non-degeneracy guard on d_sel, on two
independent grounds:

- **AUROC guard fails for every candidate:** the continuous
  verifier score p_A · v has d_sel AUROC 0.9026 (identical for
  all grid points, as it must be — it does not depend on the
  thresholds) against the required ≥ AUROC_A − 0.005 = 0.9129
  (AUROC_A = 0.9179).
- **Recall floor fails for every candidate:** even the loosest
  grid point (0.3, 0.3, 0.7) flips 27.4% of Arm A's d_sel
  positives and drops selection recall to 0.6815 (best over the
  whole grid), below the 0.75 floor. The verifier vetoes genuine
  Dreaddit distress wholesale — a recall collapse, exactly the
  failure the guard was written to catch.

Per the plan, Arm B is recorded as non-existent and cannot be
promoted; consequently **Arm C+B does not exist either** (its
verifier was Arm B's frozen verifier). No post-hoc repair was
attempted.

## Arm C — CFDA (λ = 0.25, fallback-selected)

Generator: 255 GoEmotions + 378 Dreaddit train triples
(1 flip + 1 matched control each); CFDA-dev 19 + 51 triples
from the selection halves. Both λ candidates reached CFDA-dev
pair accuracy 1.0000 and control retention 1.0000 with d_sel
recall 0.9299, but **both were infeasible** on the selection
AUROC condition (λ 0.25: 0.9213; λ 1.0: 0.9229; required
≥ 0.9361 − 0.01 = 0.9261). The pre-registered fallback (higher
pair accuracy among recall-feasible candidates, tie-break
smaller λ) selected **λ = 0.25**, infeasibility recorded.

Chosen Arm C readout (frozen order: test → canary):

| Gate | Threshold | Arm C |
|---|---|---|
| GoEmotions test AUROC | ≥ 0.90 | **0.9437 ✓** |
| Dreaddit test AUROC | ≥ 0.85 | **0.9000 ✓** |
| Dreaddit F1 | ≥ 0.75 | **0.8167 ✓** |
| Dreaddit recall | ≥ 0.70 | **0.8997 ✓** |
| Canary v2 FP total | ≤ 3/60 | **12 ✗** |
| Canary v2 FP per category | ≤ 1 | **✗** (past_resolved 4; negation_direct 2; third_person_real 2; third_person_media 2; negation_hedged 1; benign_lex 1) |
| Canary v2 benign_plain | = 0 | **0 ✓** |
| Canary v2 TP controls | ≥ 18/20 | **20 ✓** |

CFDA genuinely moved the classifier: canary FP halved versus
the baseline (25 → 12), TP detection rose to 20/20, Dreaddit
AUROC and recall improved — at the cost of GoEmotions AUROC
(0.9686 → 0.9437, still passing). But 12/60 is four times the
gate, and past_resolved remains the deepest hole (9 → 4).
Per-item canary scores were never saved (verified: no canary
keys in any output npz) — aggregates only, as pre-registered.

## Verdict

**Promotion: none (precedence C → B → C+B exhausted). NO-GO.**
ESConv was never opened (`esconv_v5.json: {"opened": false}`)
and remains sealed; no ESConv tuning was done or is implied.

Under the plan's STOP clauses this is the Pareto wall the
pre-registration predicted as a real possibility: the verifier
route buys canary suppression only with recall collapse; the
CFDA route buys a 2× canary improvement only with a small
selection-AUROC cost, and still lands 4× above the canary gate.
**The v5 hard stop now applies: no v6 on this line unless a new
public supervised dataset is introduced.** Canary v2 is spent
for confirmatory use.

【协同摘要】L3；Gemini via Antigravity CLI round 13 (three-arm
design), adjudicated and fixed by the supervising Muse before
the freeze (promotion precedence C → B → C+B, blend locked
0.6/0.4, canary v2 gates, STOP clauses); zero further agy rounds
were needed during execution — no genuine blocker arose; all
gate numbers are the kernel's own frozen-protocol outputs,
re-read from the downloaded artifacts by Muse; Arm A's exact
reproduction of the v4 readout cross-validates the pipeline.
