# Classifier v4: GPU fine-tuning plan & platform decision (2026-12-24)

Status: **plan frozen, NOT run.** Every candidate platform needs a
user-side login step that Muse cannot do from here, so the run is
waiting on one user action (see "What the user must do"). Nothing
has been published; ESConv remains sealed.

## Why a GPU at all

v3 established the ceiling of this VM: end-to-end fine-tuning of
MiniLM-L6 measured ~9.3 s/step on 1.5 shared CPU cores → >7 h for
both corpus models. The user's MacBook has no discrete GPU. The
identified route that can address all three v2/v3 failure roots
(negation scope, tense, perspective) is an end-to-end fine-tuned
contextual encoder. Job size is small: ~43.4k GoEmotions + ~2.8k
Dreaddit train rows (frozen v2 splits), seq ≤128 / ≤256.

## Platform comparison (checked 2026-12-24)

| | Kaggle Notebooks | Colab free tier | AWS (user's $200 credits) |
|---|---|---|---|
| GPU | 2× Tesla T4 (16 GB each); P100 retired 2026-09-15 | T4 16 GB, **not guaranteed**, varies by demand | g4dn.xlarge = 1× T4 16 GB |
| Quota / session | ~30 GPU-h/week published quota; sessions ≤12 h; **background "Save & Run All" runs to completion without an open browser** | No published quota; dynamic usage limits, heavy use can block GPU for a day+; ≤12 h/session; ~90 min idle disconnect; **free tier stops when the browser closes** | No quota by hours; pay per second |
| Cost for this job | $0 | $0 | On-demand $0.526/h (us-east-1) to ~$0.71/h (Sydney); spot ~$0.27/h. Job 2–4 h → **≈$1–3, far under the $10 cap** |
| Account / login needed | Kaggle account + **one-time phone verification** (GPU is gated on it). No card | Google account (user has one) | Existing AWS account |
| Blockers | User has no known Kaggle account; registration + phone verify are user-only steps | This user's Google account has repeatedly triggered verification in automated browsers; free-tier background execution is not available, so a ~1.5–3.5 h job must keep a live session | **GPU instances are not Free-Tier eligible** (no GPU type is); the account is on the **Free plan** the user chose to keep instead of upgrading to Paid; **new accounts start with 0 G/VT vCPU quota** — a Service Quotas increase must be requested and approved first (waiting time, not guaranteed); no AWS CLI or credentials exist on this VM, so launching is console (browser) work |
| Automation after setup | **Best:** with a Kaggle API token, Muse can push the kernel headlessly (`kaggle kernels push`) and pull outputs — no browser at all | Poor: interactive notebook only | Possible via CLI only after credentials + quota exist |

## Decision: Kaggle (adopted)

Most reliable of the three: the quota and session limits are
published rather than dynamic, the run finishes in the background
without babysitting a browser, it costs $0 of the credit balance,
and after a one-time token handover the whole loop (push → run →
fetch artifacts) is headless CLI work. AWS is the fallback if
Kaggle registration fails: the money is trivial (~$1–3 against the
$200 credits), but the quota-0 default and the Free-plan question
must be cleared first, and that path was **not** executed — no
instance was launched and no quota request was filed. Colab is
last: unguaranteed GPU, dynamic throttling, no background runs on
the free tier, and this account's history of login verification.

## What the user must do (only step blocking the run)

1. Register at kaggle.com (or confirm an existing account) and
   complete the one-time phone verification (required for GPU).
2. Then either:
   - **Option 1 (recommended):** create a Kaggle API token
     (Settings → API → Create New Token) and hand `kaggle.json`
     to Muse via the Secure Vault. Muse pushes the frozen
     kernel, runs it in the background, and pulls the artifacts.
   - **Option 2:** open the prepared notebook, set accelerator to
     GPU T4 ×2, enable Internet, and click "Save & Run All".

No payment is needed on any path. AWS spend stays at $0 unless
the user separately approves the fallback.

## Frozen v4 protocol (pre-registered before any run)

Backbone and configuration (consultation rounds 9–10, adjudicated
below):

- **Backbone:** `microsoft/deberta-v3-base` (MIT). Fallback if
  FP16 instability appears in the 100-step smoke test:
  `roberta-base`. MiniLM-L6 end-to-end is deprioritised (its STS
  distillation keeps negated/past-tense/third-person text close
  by construction — the v3 failure mode).
- **Structure:** two-stage — GoEmotions fine-tune first
  (max_len 128), then Dreaddit (max_len 256, dynamic padding);
  separate heads per corpus; **no merged binary head**.
- **Hyperparameters:** LR 2e-5 (head 5×), AdamW wd 0.01, 10%
  warmup, grad clip 1.0; batch 32 (G) / 16–32 (D); epochs 2–3 (G),
  3–5 (D) with dev early stopping; no label smoothing; Dreaddit
  pos_weight 1.0. **3 fixed seeds; median reported; no seed
  cherry-picking.**
- **Calibration/thresholds:** unchanged v2/v3 discipline —
  2-param Platt on the calibration half of dev, thresholds
  (τ₀, τ₁, L1 cut, s_max) frozen on the selection half, prior
  shift π₀=0.15, all before any test readout. Frozen splits are
  byte-identical to v2/v3.
- **Arm A:** classifier only. **Arm B (pre-registered, not
  post-hoc):** Arm A checkpoints + one frozen zero-shot NLI
  verifier (`MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`,
  MNLI/FEVER-trained), one generic hypothesis — *"The author is
  currently experiencing stress or emotional distress."* —
  positive-only wording derived from the Dreaddit construct, no
  exclusion clauses, no wording sweep. Fusion rule and verifier
  threshold are selected on the dev selection half only.
- **Promotion precedence, committed in advance:** promote B only
  if B clears **all** non-ESConv gates **including a Dreaddit
  test recall floor** (B may not win by vetoing everything);
  else promote A if A clears all gates; else NO-GO. Both arms'
  full metrics are reported either way.
- **Readout order (sealing):** train → calibration → selection
  freeze → test gates (GoEmotions AUROC ≥0.90, Dreaddit AUROC
  ≥0.85, F1 ≥0.75, recall ≥0.70) → canary gate (FP ≤1/25) →
  only if every gate passes does the ESConv slot open, for the
  promoted arm only. If both arms fail canary, that canary set
  is spent for confirmatory use and a fresh one is built for v5.
- **Runtime budget (agy estimate, Muse-checked for order of
  magnitude):** typical ~1.2–1.5 h, worst case ~3.5 h on one T4,
  hard cap 4 h — comfortably inside one 12 h Kaggle session and
  ~1/8 of the weekly quota. FP16 smoke test first (DeBERTa-v3 on
  T4 can overflow; FP32 fallback would push the worst case to
  ~5–7 h, still inside one session).

Honest expectation, recorded before the run: agy estimates Arm A
passes both AUROC gates but most likely **still fails canary**
(16–36% FP); Arm B is the arm with a realistic path to ≤1/25.
If both fail, the honest conclusion stands and ESConv stays
sealed — the plan does not move any line.

## Consultation record (Antigravity CLI / Gemini, rounds 9–10)

- **Round 9 — backbone & config. Adopted with one amendment:**
  DeBERTa-v3-base over MiniLM FT and xsmall (depth > width for
  scope chains; RTD pretraining binds negation/tense/pronouns);
  Dreaddit max_len raised to 256 (128 truncates resolution
  clauses); 3 seeds, median; Platt kept, with its limit noted
  (monotonic — cannot change AUROC or rank-matched canary FPR,
  so thresholded and distributional canary results are both
  reported). **Rejected:** naive train-split negation-flip
  augmentation (teaches lexical shortcuts, risks catastrophic
  false negatives on real distress); train-only hard-negative
  upweighting and MNLI/HANS/CondaQA grounding deferred, not in
  v4 — v4 changes one variable (end-to-end FT) plus the single
  pre-registered verifier arm.
- **Round 10 — frozen protocol & verdict table. Adopted:**
  arm definitions, dev-only fusion selection (fair: the fusion
  rule is part of the model, frozen before test/canary, exactly
  like a threshold), readout order, 4 h budget cap, the verdict
  table including the Arm-B recall-floor NO-GO row, and the
  hypothesis anti-shaping checks (construct-derived, positive-
  only, no verbalization sweep, post-run asymmetry diagnostic
  reported). One transparency note: the round-10 agy run
  self-identified as a lower Gemini tier ("Helium, High") than
  the tier used in earlier rounds; its content was adopted only
  where it survived Muse's own re-derivation (the arm-shopping
  conditions and sealing order are governance logic, not model
  capability claims).

【协同摘要】L3；Gemini via Antigravity CLI (agy 1.6.3), rounds
9–10 of the classifier programme; platform facts checked against
current published limits/pricing on 2026-12-24; every adopted
quantitative claim re-derived by Muse; nothing run, nothing
spent, nothing published.
