# Classifier v3 round — pre-registration (2026-12-24, before any v3 training or ESConv contact)

User instruction: keep adjudicating for more rounds; fairness is the
only hard constraint. This round attacks v2's three failed gates:
Dreaddit AUROC (0.821 vs ≥0.85), canary FP rate (48% vs ≤5%),
ESConv T3 peak-R AUROC (0.635 vs ≥0.75).

## Consultation round 5 (Antigravity CLI / Gemini) — adopted plan

Gemini's plan, verified and adopted by Muse (arithmetic spot-checked;
its T3 ceiling analysis re-derived in §T3 below):

1. **Step 1 (stdlib ceiling probe)**: Plan-B ablation of the v2 BoW
   blend on frozen Dreaddit dev CV — drop char_wb features inside
   negation scope — to measure how much of the canary failure is
   fixable without an encoder. Diagnostic only, not a candidate.
2. **Step 2 (candidate)**: fine-tune ONE pre-registered encoder,
   MiniLM-L6-H384 (`sentence-transformers/all-MiniLM-L6-v2` backbone
   with a binary head), two-stage: GoEmotions first, then Dreaddit,
   identical frozen splits/halves discipline as v2 (calibration half
   vs selection half; thresholds from selection half only).
3. **Step 3 (conditional)**: DeBERTa-v3-xsmall ONLY if MiniLM OOF CV
   AUROC on Dreaddit < 0.855 or it fails the paired canary gate.
   The trigger is decided here, before seeing results.
4. **Step 4**: single candidate evaluated ONCE on Dreaddit test,
   GoEmotions test, the canary suite, and ESConv (same script/arms
   as v2). No candidate shopping on ESConv: exactly one v3 candidate
   gets an ESConv readout.

## Frozen protocol for the encoder candidate

- Splits: identical to v2 — GoEmotions official train/dev/test with
  v1 label mapping; Dreaddit dev carved from train by post_id
  (seed 20261224, 20%), dev halves by post_id. ESConv never read
  during training/selection.
- Training: max_len 128, lr 2e-5, batch 32, ≤3 epochs/stage with
  early stop on dev-selection log-loss, class weights inverse
  frequency. Temperature (Platt) fitted on calibration half only.
- Operating points: τ₀ / L1 cut / τ₁ derived from the blended
  encoder probability on the SAME selection halves and SAME rules
  as v2 (τ₀ = GoEmotions sel-neg p95; τ₁ = smallest cut with
  LR⁺ ≥ 12 on GoEmotions sel, Dreaddit LR⁺ reported; L1 = Youden
  on GoEmotions sel, clamped τ₀ ≤ L1 < τ₁). Prior shift π₀ = 0.15
  and accumulator (decay 0.75, threshold 0.62, s_max re-derived by
  the same correlated-stream grid) unchanged in discipline.
- Runtime: ONNX export; parity check vs torch on ≥200 texts
  (max |Δp| reported). The pure-stdlib property is knowingly traded
  away — recorded as a cost, not hidden.

## Gates for v3 (pre-registered)

Non-ESConv (binding):
- G1 Dreaddit test AUROC ≥ 0.85; F1 ≥ 0.75 and recall ≥ 0.70 at L1 cut.
- G2 GoEmotions test AUROC ≥ 0.90 (no regression vs v1/v2).
- G3 Canary FP rate at L1 cut ≤ 5% on the existing 25-probe suite
  (same probes as v2 — not rewritten after seeing v2 failures
  beyond the categories already present), reported per category.
- G4 ECE ≤ 0.05 per corpus on selection halves (pre-shift).

ESConv (readout, single run):
- T2/T4/T5/T6 unchanged from v2 pre-registration.
- T3: Gemini's ceiling analysis (adopted after verification):
  the label is a single-item pre-conversation self-report;
  attenuation (label reliability ~0.5–0.65 × model reliability)
  plus n_low = 39 sampling noise (SE ≈ 0.04 even with infinite
  n_high) put a *reliable* 0.75 above the construct's plausible
  ceiling (r_text ≥ 0.45 zero-shot cross-domain from early turns).
  T3 therefore stays REPORTED against the original 0.75 line —
  the line is not moved — but the promotion-relevant readout adds,
  pre-committed here: bootstrap CI, paired comparison vs v1/v2
  peak-R AUROC, and Spearman ρ across all five intensity levels.
  A T3 point estimate < 0.75 with CI overlapping v2's and ρ not
  improved will be recorded as "construct ceiling, not model
  regression"; a point estimate ≥ 0.75 passes outright.

## Deviation note (2026-12-24, consultation round 6, BEFORE any test/ESConv readout)

Gemini's round-5 sketch had one sequential two-stage fine-tune
(GoEmotions → Dreaddit). The implemented candidate instead uses two
separate MiniLM fine-tunes (M_G, M_D) blended 0.6/0.4 exactly as
v2. Round-6 Gemini verdict: **accept** (avoids catastrophic
forgetting; keeps the comparison single-variable BoW-vs-encoder;
ESConv still sealed). Binding conditions from that round, adopted:
(1) this note, written before any readout; (2) the M_D short-turn
guard is redefined for encoders as **fixed blend weights 0.6/0.4**
(encoders have no BoW vocab-match count; a word-count rule would
reintroduce a lexical proxy) — frozen here; (3) 2× footprint and
ONNX latency recorded in the results doc. Round-6 also flagged:
M_G inverse-frequency weights imply a +2.70 logit shift, so 2-param
Platt (a, b) calibration is mandatory (already v2 discipline);
M_D truncation at max_len 128 (~29% of Dreaddit segments >96 words)
and its short schedule (144 steps) are recorded risks — the run
finishes as started and is judged on dev halves; a retrain with
max_len 256 / 3 epochs / warmup is permitted ONLY as a dev-judged
fix before any test/ESConv contact, never after.

## Deviation note 2 (2026-12-24, consultation round 7, BEFORE any test/ESConv readout)

Full MiniLM fine-tuning measured on this VM: ~9.3 s/step at
batch 32 / seq 128 on 1.5 shared CPU cores → 2,436 steps ≈ 6.3 h
for M_G alone, >7 h total. Round-7 Gemini verdict, adopted: the
v3 candidate becomes a **frozen-encoder probe** — one shared frozen
all-MiniLM-L6-v2 backbone, attention-masked mean pooling,
L2-normalized 384d embeddings, per-corpus LR heads (M_G, M_D),
fixed 0.6/0.4 blend. Protocol amendments from round 7: dynamic
padding with length-sorted batches; embeddings cached; max_len
256 for both corpora; LR C selected by 5-fold CV on TRAIN only
(never on cal — that would break cal/sel independence); 2-param
Platt on cal half only. Binding escalation rule from round 7: if
the probe fails G1 (Dreaddit AUROC ≥ 0.85) or G3 (canary ≤ 5%),
the single ESConv readout slot stays SEALED — a failure refutes
frozen STS probing, not fine-tuned encoders, and must not be
laundered through an ESConv readout. Results must carry the
round-7 limitation wording (lower bound on encoder gains; STS
objective keeps negated pairs close; fine-tuning headroom
typically ~2–6 points, unmeasured here).

## Anti-overfitting rules (unchanged, restated)

- No ESConv-derived feature, threshold, or selection decision.
- Canary suite is hand-written and fixed; it is a probe set, never
  trained on.
- If gates fail, the failure is reported; no post-hoc variant is
  promoted on ESConv evidence. DeBERTa escalation, if triggered,
  gets its non-ESConv gates first and shares the single ESConv
  readout slot only if MiniLM has not used it — if MiniLM already
  used the readout and failed, DeBERTa is reported on non-ESConv
  gates only. (Pre-committed to prevent holdout shopping.)
