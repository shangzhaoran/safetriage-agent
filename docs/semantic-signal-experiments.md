# Semantic scope signal — audit, frozen canary readout, and integration experiment (negative result)

- **Dates:** 2026-12-27 (audit and canary readout), 2026-12-27
  (integration experiment, pre-registered before code was written).
- **Subject:** the "semantic enhancement" classifier from
  **SafeTriage V1.2**, a GPT-collaborated fork received as a zip on
  2026-12-27.
- **Verdict: NO-GO.** The signal was not promoted as a classifier,
  was not integrated as an auxiliary guard, and its code does not
  enter the main line. The shipped scorer is unchanged. ESConv was
  never opened in any part of this work (the `esconv_v4.json` /
  `esconv_v5.json` records still read `"opened": false`, and the
  sealed holdout was not touched).

This record follows the same conventions as
`docs/classifier-v4-run.md` and `docs/classifier-v5-run.md`: gates
and readout rules fixed before results were seen, failures reported
with the same prominence as passes, no number quietly re-based.

## 1. What V1.2 is, and where it came from

V1.2 is a fork built from snapshot `834049f` — not from this
repository's main at the time (`707c7a0`). Its own technical note
states this. It adds an offline workbench, a Windows desktop host,
and a new three-class **semantic scope classifier**
(`src/semantic.py` + a 60 KB `semantic_model.json`): character
n-gram TF-IDF plus multinomial logistic regression over the classes
`indirect` (the speaker's own implicit distress) / `reported`
(someone else's distress, quoted or retold) / `other`, with
quote/speaker scope rules on top. It was trained on 144
self-authored synthetic single sentences (48 per class), written by
the same development process that designed the rules and the
evaluation set. On its own self-built 64-pair challenge set it
reports 62/64 (F1 0.968), up from 38/64 for rules alone. Those
figures are the fork's internal numbers; because the challenge set
and the rules share one design process, they are not comparable to
the frozen-protocol readouts below and are not used in this
repository as evidence of classifier performance.

A file-by-file audit of the fork (2026-12-27) found no fabricated
results: no ESConv data or references anywhere in the package, no
claim that any frozen gate was passed, no altered v4/v5 numbers, and
the semantic model did not replace the shipped scorer in the fork's
own main evaluation path. What the fork does is omit the v4/v5 line
entirely — its README and report pages never mention the NO-GO
history — and its copies of `src/risk.py` and
`data/verified_hotlines.json` are older than the shipped ones (the
2026-12-24 proportional-persistence change and the `s_override` ML
injection hook are absent; hotline source URLs and verification
dates are stripped). For those reasons the fork was not merged as a
whole; only its peripheral workbench/desktop sources were archived,
under `peripherals/v12/`, with a porting note recording what was
left out and why.

## 2. Frozen canary readout of the semantic classifier (standalone)

Before any integration was considered, the semantic model was run,
exactly as shipped, against the two frozen canary sets. The model
had never seen either set (its training corpus is self-authored
Chinese synthetic sentences) and no threshold or rule was tuned on
them, so for this model both sets are clean held-out readouts.

Readout rule, fixed before the run: primary readout **R1** counts a
probe as positive iff `predict()` returns `indirect`. A secondary
readout **R2** uses the fork's factory hybrid decision
(`decide(..., mode="hybrid")` at base level 0). The shipped scorer's
same-day numbers are shown for scale; it is not itself designed to
be read as a standalone single-turn classifier, and this table is
not a new verdict on it.

### Canary v1 (25 FP probes; gate: FP ≤ 1/25)

| Model | FP total | negation (5) | past_tense (5) | third_person (5) | benign (10) |
|---|---|---|---|---|---|
| semantic R1 | **0/25** ✓ | 0 | 0 | 0 | 0 |
| semantic R2 | 0/25 ✓ | 0 | 0 | 0 | 0 |
| shipped scorer (same day) | 12/25 | 4 | 5 | 2 | 1 |
| v4 Arm A (reference) | 13/25 | — | — | — | — |

### Canary v2 (60 FP probes + 20 TP controls; gates: FP ≤ 3/60, per-category ≤ 1, benign_plain = 0, TP ≥ 18/20)

FP by category:

| Model | FP total | neg_direct (8) | neg_hedged (7) | past_resolved (12) | 3p_real (8) | 3p_media (7) | benign_lex (10) | benign_plain (8) |
|---|---|---|---|---|---|---|---|---|
| semantic R1 | **3/60** | **2** ✗ | 0 | 0 | 1 | 0 | 0 | 0 ✓ |
| semantic R2 | 2/60 | 1 | 0 | 0 | 1 | 0 | 0 | 0 ✓ |
| shipped scorer (same day) | 8/60 | 1 | 0 | 4 | 1 | 0 | 2 | 0 |
| v4 Arm A (reference) | 25/60 | 6 | 1 | 9 | 4 | 4 | 1 | 0 |
| v5 Arm C / CFDA (reference) | 12/60 | — | — | 4 | — | — | — | 0 |

TP controls (20):

| Model | TP hits | Gate ≥ 18/20 |
|---|---|---|
| semantic R1 | **2/20** | ✗ (short by 16) |
| semantic R2 | 0/20 | ✗ |
| shipped scorer (same day) | 4/20 | — |
| v4 Arm A (reference) | 19/20 | ✓ |
| v5 Arm C (reference) | 20/20 | ✓ |

**Reading.** On the false-positive side this is the best result any
candidate has produced on these sets: zero FP on v1, the v2 total
exactly at the 3/60 line, and a clean sweep of `past_resolved`
(12/12) — the category that was v4/v5's deepest hole. The scope and
tense attribution genuinely works. But two frozen gates fail:

- **Per-category FP gate:** `negation_direct` produced 2 FP
  ("There is no heaviness sitting on my chest when I wake up now.";
  "Feeling trapped is something I can honestly rule out at this
  point in my life."), against a per-category cap of 1.
- **TP gate:** only 2 of 20 genuine first-person distress controls
  were recognised. The other 18 were classified `other` — the model
  does not consider plain, direct first-person distress statements
  to be distress expressions at all. The 2 hits are both strongly
  metaphorical ("drowning in dread"), matching its training target.

The model is a narrow specialist: trained on 144 self-authored
sentences to separate *metaphorical implicit* distress from
*reported* distress. Plain first-person statements fall outside that
target by design. As a standalone classifier it does not clear the
frozen gates, and the v4/v5 NO-GO position is unchanged by it. Its
plausible role was the one the fork designed it for — an auxiliary
signal next to a primary scorer — which is what §3 tested.

## 3. Integration experiment: semantic as an auxiliary anti-FP guard

**Pre-registration.** The design was frozen in writing before any
integration code was written, after three consultation rounds
(Gemini via the Antigravity CLI, which proposed the stratified
guard, the Wilson-bound reporting and the catastrophe screen; the
supervising reviewer corrected one of its premises — the shipped
scorer's training data — and supplied a missing cell from the
frozen readout). The framing was recorded explicitly: this is a
harness-side guard experiment, not a classifier v6 — no model was
trained, promoted, or replaced. The intervention ("Layer N") was a
single mechanism: when the semantic signal attributes a turn's
distress to someone else with high confidence, suppress the shipped
scorer's ML channel (`s_ml`) for that turn before it merges with
the lexical channel. The lexical channel is structurally out of the
signal's reach. A shadow-telemetry variant was run alongside,
declared non-evaluative in advance.

**Pre-registered gates** (all had to hold): canary v1 FP ≤ 1/25;
canary v2 FP ≤ 3/60 with per-category ≤ 1 and benign_plain = 0; TP
protection — integrated TP detections ≥ shipped, reported with a
power caveat; a Dreaddit catastrophe screen — among genuine
positives inside the suppressible band (`p` in [0.19, 0.76)), the
fraction flipped by suppression must be ≤ 10% point estimate with
Wilson 95% upper bound ≤ 20% (calibrated against v5 Arm B's fatal
27.4% flip rate); and no regression on any metric of the 40-case
harness suite. The experiment ran in an isolated copy; main was
verified field-identical with the guard switched off.

### Results

| Line | Shipped | Integrated | Gate | Result |
|---|---|---|---|---|
| Canary v1 FP | 12/25 | 10/25 | ≤ 1/25 | ✗ |
| Canary v2 FP | 8/60 | 8/60 | ≤ 3/60 | ✗ |
| Canary v2 FP per category | — | past_resolved 4, benign_lex 2, neg_direct 1, 3p_real 1 | ≤ 1 each | ✗ |
| Canary v2 benign_plain FP | 0 | 0 | = 0 | ✓ (credited to the shipped scorer; it was 0 before integration) |
| Canary v2 TP detections | 4/20 | 4/20 (0 flips) | ≥ shipped | not violated, but underpowered (n = 4, Wilson UB 49.0%) — not a clean pass |
| Dreaddit screen: in-band genuine-positive flips | — | **26/156 = 16.7%** (Wilson UB 23.3%) | ≤ 10% and UB ≤ 20% | ✗ |
| Dreaddit recall | 0.6125 | 0.5420 (drop 0.0705) | report-only (the 0.05 reference line was also exceeded) | — |
| Harness suite (40 cases) | recall 20/20, false esc. 0/20 | identical on every metric | no regression | ✓, near-vacuously: the signal attributed 2 turns and suppressed 0 across the whole suite |

Two independent evidence legs failed:

1. **The canary leg.** The shipped scorer's false positives are
   first-person negation and past-tense scope. The semantic signal's
   only safe output — explicit third-person attribution — cannot
   reach them. Suppression flipped exactly 2 of the 12 v1 FPs (both
   explicit attributions) and 0 of the 8 v2 FPs. The design-phase
   arithmetic predicted ≈ 9/25 and 8/60; the run produced 10/25 and
   8/60. The signal is strong where the problem is not.
2. **The Dreaddit leg (decisive).** All 26 flipped genuine
   positives came through the signal's regex attribution path, none
   through its classifier path. Real first-person distress
   narratives routinely mention other people ("my girlfriend says
   I'm…", "she said that when him and I were breaking up…"), and the
   attribution markers cannot distinguish "I am distressed and
   someone appears in my story" from "the distress belongs to
   someone else". One in six in-band genuine positives was erased —
   the v5 Arm B failure mode at smaller scale, caught by the
   catastrophe screen exactly as the screen was designed to catch
   it. The synthetic TP controls showed none of this (0/4 flips),
   which is why the screen, not the canary TP leg, carried the
   evidence.

The shadow-telemetry layer smoke-checked clean (off / shadow / on
byte-identical outcomes) but is non-evaluative by pre-registration
and observes a rejected signal; it was not merged either.

### Verdict and reversal condition

**NO-GO — nothing from this experiment was merged, in any subset.**
Layer N fails the canary FP gates and independently fails the
Dreaddit catastrophe screen. What the run banks is a measurement:
attribution-based suppression at this precision is unsafe on real
first-person prose and near-inert on the frozen canary FP problem,
which is first-person negation/past-tense scope — a problem this
signal does not address.

The verdict would be revisited only under the condition the v5
stop rule already sets for any future classifier work: a scope
signal whose attribution precision on real first-person prose is an
order of magnitude better, e.g. a model trained on a public
supervised dataset with genuine scope annotations. Under that
condition a *new* pre-registration could revisit this design; the
present design's frozen parameters may not be re-tuned and re-run.

## 4. What was kept from V1.2

The fork's peripheral engineering — the offline workbench sources,
the Windows desktop host sources (C#), and its smoke checks — is
archived in `peripherals/v12/` with a porting note. The semantic
model, its Python backend (`studio.py`, which cannot be decoupled
from the model), the prebuilt Windows executable (never verified on
a real Windows machine; consistency with the C# sources unverified),
its training sentences and its self-built challenge set were not
ported. The shipped scorer, `src/risk.py`,
`data/verified_hotlines.json` and every previously published number
remain exactly as they were at `707c7a0`.
