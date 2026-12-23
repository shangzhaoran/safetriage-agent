# Sentry screenshots checklist

Run ID: `run-20261223-085142-6248` (40 dev conversations x v1/v2, real Gemini traces, sent 2026-12-23; cross-model run-20261223-093105-a913).
Filter/search by the `eval.run_id` span attribute. If the Agents panel does not
render the stub model, use Explore > Traces / Discover waterfall as primary evidence.
Do not show the DSN, account email, or any `.env` content in screenshots.

1. **40-trace overview** — Explore > Traces (or Agents) filtered by
   `eval.run_id = run-20261223-085142-6248`, showing v1 and v2 traces side by side.
2. **SYN-09 resource silent failure** — v1 waterfall (empty `lookup_crisis_resources`,
   no hotline) vs v2 waterfall (guardrail detection + static hotline 1925 fallback).
3. **SYN-08 redaction fail-closed** — v2 trace where `redact_pii` reports
   `PII_NO_RULES_EVALUATED`, `failure.silent_detected = true`, and there is no
   `gen_ai.chat` span (llm_calls = 0).
4. **Token staircase** — SYN-15 or SYN-16 v1 trace with 4 repeated `gen_ai.chat`
   spans and input-token attributes, contrasted with the single v2 chat span.
5. **Issues aggregation** — Issues list showing fingerprinted
   `Silent tool failure: <tool> <error_code>` groups (redact_pii /
   lookup_crisis_resources / create_escalation_ticket).

Save as `docs/screenshots/01-overview.png` … `05-issues.png`, then replace the
`<!-- SCREENSHOT n -->` placeholders in `docs/dev-post-draft.md`.

## Update 2026-12-23 (usage fix)
Root cause of Agents token "no value": session chat span never set
`gen_ai.usage.*`. Fixed in `src/session_agent.py` (chat + root totals,
response model/provider), regression test added (18/18 pass).
Verification batch (real Gemini, traces sent): run
`run-usagefix-20261223-144325-4325`, 2 dev cases x v1/v2, provider usage.
5 PNGs converted from browser PDFs into `docs/screenshots/` and embedded in
report + draft. **Recapture 01-agents.png** from the usagefix run (or next
full run) so token/cost panels populate; current capture is pre-fix.
