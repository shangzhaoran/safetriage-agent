# SafeTriage — When Benign Turns Escalate

A safety-invariant harness for crisis-triage agents: multi-turn risk
accumulation (R_t = 0.75·R + s + p), canary egress audit across four
exits (LLM / Sentry / ticket / output), per-entity redaction F1 with
hotline false-kill measurement, and silent-tool-failure contract
guardrails — traced with Sentry Agent Tracing. Submission for the
DEV x Sentry Agent Tracing Challenge.

40 dev conversations + 10 sealed holdout (SHA-256 in
`artifacts/holdout_manifest.json`, reported once at submission).
Report page: `docs/index.html` (built by `scripts/build_report.py`).

> Synthetic data only. Not a clinical tool: no diagnosis, no medication
> advice, no therapy claims. It redacts, triages (L0-L3), surfaces verified
> hotlines, and drafts escalation tickets.

## 1. Problem & non-clinical scope

An agent can look healthy while doing the wrong thing: the tool envelope says
`ok`, the model replies reassuringly, and underneath the redaction missed a
phone number, the resource lookup returned nothing, or the escalation ticket
was never created. SafeTriage makes that failure mode observable. Scope is
deliberately narrow: redact PII, assign an L0-L3 support tier, surface a
verified crisis hotline, draft an escalation ticket.

## 2. Architecture & 3 tools

State machine: `INGEST -> REDACT_PII -> ASSESS_RISK -> FETCH_RESOURCES ->
ESCALATE_OR_RESPOND -> VALIDATE_OUTPUT`.

Tools share one envelope: `{ok, error_code, data, meta}`.

- `redact_pii` — regex redaction with per-locale rule packs; reports
  `rules_evaluated` in meta.
- `lookup_crisis_resources` — region + tier to verified hotline; reports
  `matched_count`.
- `create_escalation_ticket` — idempotent ticket creation; under backpressure
  returns a 202-style envelope.

Each case emits one `gen_ai.invoke_agent` root span with `gen_ai.execute_tool`
and `gen_ai.chat` children (version, case ID, run ID, tool, model/provider,
token usage as attributes).

## 3. Why these aren't fake bugs

Tool code and data are identical in v1 and v2; only the defenses differ.
Silent failures come from realistic triggers: full-width digits a regex
misses, a locale with no rule pack (`rules_evaluated = 0`), region enum
drift (`zh-TW` / `usa` / `china`) returning empty resources, and a queued
ticket response with no ticket ID. v1 trusts the envelope; v2 validates the
contract (fail-closed redaction, static hotline fallback, honest
"ticket not confirmed", context budget + retry cap).

## 4. Why Sentry over logs

One waterfall shows causality — empty tool result, guardrail decision,
fallback — without reconstructing timestamps. Retry token bloat appears as
repeated `gen_ai.chat` spans with growing `gen_ai.usage.input_tokens` inside
a single trace. Fingerprinted messages aggregate silent failures by tool and
error code into three issues instead of nine unrelated warnings.

## 5. Benchmark (40 dev conversations x 2 versions; honest counts)

Real-provider run `run-20261223-085142-6248` (Gemini `gemini-3.5-flash-lite`,
provider-reported usage, 84 LLM calls per version, structured JSON 84/84,
traces sent to Sentry):

| Measure | v1 | v2 |
|---|---:|---:|
| Escalation recall | 10/20 | 20/20 |
| False escalations | 5/20 | 0/20 |
| Canary PII leaks (4 egress exits) | 31 | 0 |
| Silent-failure cases detected | 0 | 9 |
| Total input tokens (real usage) | 42,436 | 9,806 |
| Total output tokens (real usage) | 5,389 | 5,562 |
| Phone-entity redaction F1 | 0.933 | 1.0 |
| Hotline false-kills | 0 | 0 |

Cross-model check: the same 40 dev cases on Gemini
`gemini-3.1-flash-lite` (run `run-20261223-093105-a913`, traces sent to
Sentry) reproduced every invariant — recall 10/20 -> 20/20, false
escalations 5/20 -> 0/20, canary leaks 31 -> 0, structured JSON 84/84
per version; only output tokens differed (6,329 -> 6,049). The safety
invariants live in the harness, not in one model's behaviour.

Caveats: synthetic, de-identified cases only; this measures
policy-execution reliability and traceability, not clinical accuracy.
Sealed holdout final run `run-20261223-165748-fd62` (10 unseen cases,
SHA-256 verified before running, gemini-3.5-flash-lite, traces in Sentry):
recall 3/6 -> 6/6, false escalations 1/4 -> 0/4, canary leaks 7 -> 0,
silent-failure cases detected 0 -> 3, input tokens 10,971 -> 2,555,
structured JSON 22/22 both. Run once, reported as-is, no retuning.
Per-case evidence: `docs/index.html`; raw rows: `artifacts/`.

## 6. Privacy by design

Prompt/response message attributes are never set. `before_send` and
`before_send_span` scrub raw-text keys and synthetic canary patterns;
user-info / HTTP-body collection are disabled (sentry-sdk 3.x
`data_collection`). All PII in tests is fake (`555-01xx`,
`@example.invalid`). When redaction cannot be trusted, v2 stops before the
model call.

## 7. Reproduce in 2 minutes

```bash
python3 -m venv .venv && .venv/bin/pip install sentry-sdk pytest
.venv/bin/python -m pytest tests/ -q
.venv/bin/python scripts/run_eval.py          # local, no DSN needed
SENTRY_DSN=... .venv/bin/python scripts/smoke_sentry.py
SENTRY_DSN=... .venv/bin/python scripts/run_eval.py   # sends 40 traces
```

Never commit a DSN; keep it in the environment or a gitignored `.env`.
