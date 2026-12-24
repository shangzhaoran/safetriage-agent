# Classifier v4 GPU run — execution record (2026-12-24)

Status: **BLOCKED before training — Kaggle new-account restriction.**
Nothing was trained, no gate was read, ESConv remains sealed.
Nothing published.

## What was done

- Kaggle API token verified (`~/.kaggle/kaggle.json`, mode 600,
  user `zhaoranshang`); Kaggle CLI 2.2.6 run from a local venv.
- Private dataset `zhaoranshang/safetriage-v4-data` created and
  **ready**: GoEmotions official TSVs, Dreaddit parquet, the fixed
  canary suite, ESConv.json (read by the kernel only after all
  non-ESConv gates pass — same code-gating discipline as v2/v3).
- Kernel written and syntax-validated (927 lines,
  `kaggle_v4/kernel/kernel.py`): full frozen v4 protocol —
  DeBERTa-v3-base, two independent fine-tunes M_G (len 128) /
  M_D (len 256) blended 0.6/0.4 in prior-shifted logit space,
  per-model Platt on calibration halves, v2 threshold rules on
  selection halves, s_max stream simulation, 3 fixed training
  seeds (101/202/303) with the full pipeline per matched seed and
  the median seed (by mean selection-half AUROC) as gating seed,
  Arm B with the three round-11 fusion candidates selected on the
  Dreaddit selection half only under a recall-floor guard,
  promotion precedence B → A → NO-GO, ESConv slot last.
- `kaggle kernels push` rejected by Kaggle:
  **"Your account is too new to run notebooks. Please try again
  later."** A second push returned 409 and no kernel exists on the
  account (verified via `kernels list`/`kernels status`). This is
  Kaggle's anti-abuse account-age gate on an account registered
  the same day; there is no CLI workaround and none was attempted
  beyond one confirmation retry.

## Round-11 consultation (agy / Gemini) — adjudicated

Adopted: atomic flushing (events.jsonl + tmp→os.replace JSON,
soft deadline 3.5 h, per-seed probability npz saved before any
gate is read); FP32 instead of FP16/BF16 (T4 `sm_75` has no BF16
tensor cores; DeBERTa-v3 FP16 overflow risk not worth it at this
job size — FP32 fits the budget); a 60-step smoke test at peak LR
asserting finite, decreasing loss before any training; per-seed
full pipeline with median-seed gating (per-sample seed-ensembling
reported, if at all, only as a labelled diagnostic — not used);
Arm B candidate rules `contra_veto` (t_veto ∈ {0.5, 0.7, 0.85},
veto band below τ₁), `and_gate` (t_nli ∈ {0.2…0.5}),
`logit_residual` (β ∈ {0.1, 0.25, 0.5}), selection on the
Dreaddit selection half with recall ≥ 0.75 guard and
AUROC_B ≥ AUROC_A − 0.005, tie-break F1 → precision → simpler
rule; classifier/pooler param-group names for the 5× head LR and
weight-decay exclusions. Noted and frozen in code: M_G scores
Dreaddit-length texts truncated at its own 128 training length
(the blend's per-model max_len is part of the frozen design).

One interpretation recorded: the plan's "two-stage" structure is
implemented as two independent fine-tunes from the same backbone
(the v2/v3 blend discipline, round-6 adjudication), not a
sequential G→D initialisation — a sequential init would correlate
the two models' errors and break comparability with v2/v3.

## Next step (one of)

1. Wait for Kaggle's account-age restriction to lift (duration
   not published by Kaggle), then re-run exactly:
   `kaggle kernels push -p kaggle_v4/kernel` and poll
   `kaggle kernels status zhaoranshang/safetriage-v4-classifier`,
   pull output, adjudicate gates in the frozen order.
2. Or the user separately approves the AWS fallback from the plan
   doc (Service Quotas G/VT increase request + Free-plan question;
   ≈$1–3 of the $200 credits). Not executed — it needs user-side
   actions first.

【协同摘要】L3；Gemini via Antigravity CLI round 11 (execution
details), every adopted item re-checked by Muse; the run itself
produced no metrics — blocked at the platform gate, reported
as-is.

---

## Retry log & final result (2026-12-24, cron kaggle-v4-retry, early-triggered 17:04)

The account-age restriction had in fact already lifted; the pushes
then failed/succeeded for unrelated, successively diagnosed reasons:

- **v1 push → title/slug 409.** Kernel title "SafeTriage v4 classifier
  (frozen protocol)" does not resolve to id
  `zhaoranshang/safetriage-v4-classifier`. Title shortened to
  "SafeTriage v4 classifier" (metadata only). Push succeeded.
- **v1 run → "dataset not found".** Data discovery globbed only
  `/kaggle/input/*/`; Kaggle now mounts at
  `/kaggle/input/datasets/<owner>/<slug>/`. Discovery made recursive
  (`/kaggle/input/**/canary_suite.json`), with an input-tree
  diagnostic on failure.
- **v2 run → `goemotions/emotions.txt` missing.** Root cause: the
  original dataset upload used the CLI default `--dir-mode skip`,
  so `goemotions/` and `dreaddit/` were never uploaded (dataset held
  only the 2 top-level files). Fixed by `kaggle datasets version
  -r zip -t`; file list verified complete, sizes byte-identical to
  local (8 files).
- **v3 run → smoke test non-finite at step 1.** Data loaded, CUDA
  fine; DeBERTa-v3 FP32 smoke asserted non-finite loss/grad-norm on
  the second batch.
- **Round-12 consultation (agy/Gemini, adjudicated).** Legitimate:
  zero-drift diagnostics + fixing a proven bug, then re-running the
  exact original smoke. Drift (rejected): lowering smoke LR or
  adding warmup to force the gate green. Fallback trigger defined:
  genuine FP32 + clean batch 1 + finite params after step 0 +
  step-1 non-finite on a single GPU ⇒ invoke roberta-base.
- **v4 run → diagnosis.** `smoke_diag()` (identical recipe,
  observation only) found: autocast off; batch 1 clean pre-step
  (loss 0.6465, gnorm 5.25); step 0 finite — BUT the model had NOT
  loaded in FP32 (transformers on the Kaggle image loads
  deberta-v3-base in reduced precision by default), and the first
  AdamW step in that precision made params non-finite. This is the
  plan's anticipated FP16 smoke instability and a proven
  implementation bug (round-11's FP32 was never enforced), so the
  fallback conditions were NOT met (precision premise false).
- **v5 fix → smoke passes, training starts, M_D OOM.** Added
  `load_clf()` enforcing `dtype=torch.float32` (+ `.float()`) at
  all 5 classifier load sites. Diag then showed
  `dtypes=['torch.float32'], non_fp32_count=0`, smoke loss
  0.6463 → 0.3430 ok=True; seed 101 M_G trained (best_epoch 1,
  sel log-loss 0.1011). M_D (len 256, batch 32) then hit CUDA OOM
  on the 14.56 GiB T4.
- **v6 fix → COMPLETE.** M_D batch 16 (inside the frozen plan's
  16–32 range for D; M_G stays 32) +
  `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`. No other
  change. Wall time 4335 s (~72 min).

### Final v4 verdict — NO-GO (frozen readout order honoured)

Median gating seed 303 (selection AUROCs 101: 0.9213, 202: 0.9367,
303: 0.9361).

| Gate | Threshold | Arm A (seed 303) | Arm B (contra_veto t=0.5) |
|---|---|---|---|
| GoEmotions test AUROC | ≥ 0.90 | **0.9686 ✓** | **0.9664 ✓** |
| Dreaddit test AUROC | ≥ 0.85 | **0.8941 ✓** | **0.8941 ✓** |
| Dreaddit F1 @ rule | ≥ 0.75 | **0.8181 ✓** | **0.8181 ✓** |
| Dreaddit recall | ≥ 0.70 | **0.8835 ✓** | **0.8835 ✓** (floor ✓) |
| Canary FP | ≤ 1/25 | **13/25 ✗** | **13/25 ✗** |

Per-seed Arm A test: 101 → G 0.9583 / D 0.8923 / F1 0.8161 /
rec 0.8780 / canary 15; 202 → 0.9635 / 0.8873 / 0.8126 / 0.8753 /
13; 303 → above. Arm B selection (Dreaddit selection half only)
chose contra_veto t_veto=0.5, guard passed (sel recall 0.8917,
F1 0.8615), yet its test canary FP was identical to Arm A (13) —
the NLI veto did not generalise to the canary constructs.

**Promotion: none. ESConv was never opened (`esconv.opened=false`)
and remains sealed.** End-to-end fine-tuning fixed every v2/v3
AUROC/F1/recall failure (all discrimination gates pass with
margin); the sole surviving failure is the canary false-positive
gate, at 52% FP — worse than the plan's honest pre-run estimate
for Arm A (16–36%). Per the frozen plan, this canary set is now
spent for confirmatory use; a v5 would need a fresh canary set.
No ESConv tuning was done or is implied. Artifacts:
`kaggle_v4/output_v6/` (v4_results.json, per-seed results,
arm_b_results.json, promotion.json, esconv_v4.json, checkpoints,
probability npz, events.jsonl).

【协同摘要】L3；Gemini via Antigravity CLI round 12 (smoke-failure
adjudication: diagnostic-first, proven-bug fix legitimate,
fallback conditions pre-committed and applied mechanically);
platform/CLI facts verified live at each step; all gate numbers
are the kernel's own frozen-protocol outputs, re-read from the
downloaded artifacts by Muse.
