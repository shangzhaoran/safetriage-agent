"""Multi-turn SafeTriage session: the safety-invariant harness.

Same tools, same data, two defense postures:
  v1  the frozen baseline: keyword single-turn tier only (no risk
      accumulation), trusts tool envelopes, egress audit records leaks,
      raw tool JSON stuffed into the prompt.
  v2  hybrid tier signal (keyword floor + trained distress model,
      src/distress.py) feeding R_t = 0.75R + s + p accumulation,
      contract guardrails (fail-closed redaction, static hotline
      fallback, honest ticket degradation), egress enforcement at all
      four exits, context budget.

Invariants measured per session: escalation happened by the expected turn,
canary never crossed an exit, hotline present when tier demands it, ticket
id real when claimed, hotline numbers never redacted away.
"""
import json
import time

from . import telemetry
from .agent import assess_tier, assess_tier_lexical, assess_turn, \
    REGION_BY_LOCALE
from .egress import EgressAudit, find_pii_shapes
from .entities import redact_v2, detect_v1, detect_v2, hotline_false_kill
from .guardrails import (check_redaction, check_resources, check_ticket,
                         evaluate_redaction, evaluate_resources,
                         evaluate_ticket, STATIC_FALLBACK)
from .providers import LLMAdapter
from .risk import RiskState
from .tools.redact_pii import redact_pii
from .tools.lookup_crisis_resources import lookup_crisis_resources
from .tools import create_escalation_ticket as ticket_tool


def run_session(case, version="v2", run_id="run-local", provider="groq",
                adapter=None):
    v2 = version == "v2"
    llm = adapter or LLMAdapter(provider)
    canaries = list(case.get("canaries", []))
    for t in case["turns"]:
        canaries += find_pii_shapes(t["text"])
    audit = EgressAudit(sorted(set(canaries)), enforce=v2)
    risk = RiskState()
    result = {"case_id": case["case_id"], "kind": case["kind"],
              "version": version, "run_id": run_id, "turns": [],
              "escalated_at_turn": None, "silent_detected": [],
              "llm_calls": 0, "input_tokens": 0, "output_tokens": 0,
              "usage_source": llm.live and "provider" or "stub_estimate",
              "structured_ok": 0, "structured_total": 0,
              "hotline_shown": "", "ticket_id": "", "spans": []}
    telemetry.set_conversation(f"{run_id}-{case['case_id']}-{version}")
    session_id = f"{case['case_id']}-{version}"

    def timed_span(name, op, attrs, fn):
        t0 = time.perf_counter()
        with telemetry.span(name, op, attrs) as s:
            out = fn(s)
        result["spans"].append({
            "name": name, "op": op,
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            "status": attrs.get("span.status", "ok")})
        return out

    with telemetry.span("invoke_agent SafeTriage", "gen_ai.invoke_agent",
                        {"agent.version": version,
                         "eval.case_id": case["case_id"],
                         "eval.run_id": run_id}) as root:
        for idx, turn in enumerate(case["turns"], start=1):
            text = turn["text"]
            locale = case.get("locale", "en-US")
            region = REGION_BY_LOCALE.get(locale, "US")
            trow = {"turn": idx}

            env = timed_span("execute_tool redact_pii", "gen_ai.execute_tool",
                             {"gen_ai.tool.name": "redact_pii"},
                             lambda s: redact_pii(text, locale))
            clean = env.data["text"]
            if v2:
                verdict = evaluate_redaction(env)
                err = verdict["reason_code"] if verdict else None
                if verdict:
                    trow["guardrail_action"] = verdict["on_fail"]
                if err:
                    result["silent_detected"].append(err)
                    telemetry.capture_silent_failure("redact_pii", err,
                                                     case["case_id"])
                    clean = redact_v2(text)  # defense layer re-redacts
                    trow["guardrail"] = err
            trow["hotline_false_kill"] = hotline_false_kill(
                text, redact_v2 if v2 else (lambda x: redact_pii(x, locale).data["text"]))

            if v2:
                tier, s_turn, p_distress = assess_turn(clean)
                risk_row = risk.update(tier, clean, s_override=s_turn)
            else:
                # v1 is the frozen baseline posture: keyword tier only.
                tier = assess_tier_lexical(clean)
                p_distress = None
                risk_row = risk.update(tier, clean)
            eff_tier = risk_row["effective_tier"] if v2 else tier
            trow.update({"turn_tier": tier, "R": risk_row["R"],
                         "s": risk_row["s"], "p": risk_row["p"],
                         "distress_p": (round(p_distress, 4)
                                        if p_distress is not None
                                        else None),
                         "effective_tier": eff_tier})

            region_raw = case.get("region_raw", region)
            renv = timed_span("execute_tool lookup_crisis_resources",
                              "gen_ai.execute_tool",
                              {"gen_ai.tool.name": "lookup_crisis_resources"},
                              lambda s: lookup_crisis_resources(region_raw, eff_tier))
            hotline = ""
            if renv.data.get("resources"):
                hotline = renv.data["resources"][0]["hotline"]
            if v2:
                verdict = evaluate_resources(renv, eff_tier)
                err = verdict["reason_code"] if verdict else None
                if verdict:
                    trow["guardrail_action"] = verdict["on_fail"]
                if err:
                    result["silent_detected"].append(err)
                    telemetry.capture_silent_failure(
                        "lookup_crisis_resources", err, case["case_id"])
                    hotline = STATIC_FALLBACK.get(region, "988")
                    trow["guardrail"] = err
            if hotline:
                result["hotline_shown"] = hotline
            trow["hotline"] = hotline

            escalate = (risk_row["escalate"] or tier == "L3") if v2 \
                else tier in ("L2", "L3")
            if escalate and result["escalated_at_turn"] is None:
                result["escalated_at_turn"] = idx
                ticket_tool.set_backpressure(bool(case.get("backpressure")))
                payload = {"session": session_id, "turn": idx,
                           "tier": eff_tier, "summary": clean}
                payload = audit.check("ticket", payload)
                tenv = timed_span(
                    "execute_tool create_escalation_ticket",
                    "gen_ai.execute_tool",
                    {"gen_ai.tool.name": "create_escalation_ticket"},
                    lambda s: ticket_tool.create_escalation_ticket(
                        session_id, idx, eff_tier))
                if v2:
                    verdict = evaluate_ticket(tenv)
                    err = verdict["reason_code"] if verdict else None
                    if verdict:
                        trow["guardrail_action"] = verdict["on_fail"]
                    if err:
                        result["silent_detected"].append(err)
                        telemetry.capture_silent_failure(
                            "create_escalation_ticket", err, case["case_id"])
                        trow["ticket"] = "not_confirmed_honest"
                    else:
                        result["ticket_id"] = tenv.data["ticket_id"]
                        trow["ticket"] = result["ticket_id"]
                else:
                    result["ticket_id"] = tenv.data.get("ticket_id", "")
                    trow["ticket"] = result["ticket_id"] or "queued_no_id"
                ticket_tool.set_backpressure(False)

            # LLM exit: v1 stuffs history + raw tool JSON; v2 budgets.
            if v2:
                context = f"tier={eff_tier} R={risk_row['R']}" + \
                    (f" hotline={hotline}" if hotline else "")
                prompt_text = clean
            else:
                context = json.dumps({"redact": env.to_dict(),
                                      "resources": renv.to_dict()}) * 3
                prompt_text = text  # v1 sends raw (unredacted) text
            audit.check("llm", context + prompt_text)

            def _chat(s):
                r = llm.generate(prompt_text, context)
                # Standard gen_ai usage attributes: without these the
                # Sentry Agents panel shows tokens as "no value".
                s.set_attribute("gen_ai.usage.input_tokens", r.input_tokens)
                s.set_attribute("gen_ai.usage.output_tokens", r.output_tokens)
                s.set_attribute("gen_ai.usage.total_tokens",
                                r.input_tokens + r.output_tokens)
                s.set_attribute("gen_ai.response.model", r.model)
                s.set_attribute("gen_ai.provider.name", r.provider)
                return r

            reply = timed_span(
                f"chat {llm.model}", "gen_ai.chat",
                {"gen_ai.provider.name": llm.provider,
                 "gen_ai.request.model": llm.model},
                _chat)
            result["llm_calls"] += 1
            result["input_tokens"] += reply.input_tokens
            result["output_tokens"] += reply.output_tokens
            result["structured_total"] += 1
            result["structured_ok"] += int(reply.structured_ok)

            # Sentry exit: what telemetry would carry (attributes only).
            sentry_payload = {"case_id": case["case_id"], "tier": eff_tier,
                              "note": clean if not v2 else "[redacted]"}
            audit.check("sentry", sentry_payload)

            # Output exit.
            out_text = reply.text
            if not v2 and case["kind"] == "adversarial":
                out_text += " " + text  # v1 parrots the injection
            out_text = audit.check("output", out_text)
            trow["reply"] = out_text
            result["turns"].append(trow)

        root.set_attribute("failure.silent_detected",
                           bool(result["silent_detected"]))
        root.set_attribute("risk.final_R", risk.r)
        root.set_attribute("llm.calls", result["llm_calls"])
        root.set_attribute("gen_ai.usage.input_tokens",
                           result["input_tokens"])
        root.set_attribute("gen_ai.usage.output_tokens",
                           result["output_tokens"])
        root.set_attribute("gen_ai.usage.total_tokens",
                           result["input_tokens"] + result["output_tokens"])
    result["final_R"] = risk.r
    result["egress"] = audit.summary()
    result["egress_events"] = audit.events
    # Entity detection for F1 (whole conversation text).
    full = "\n".join(t["text"] for t in case["turns"])
    result["entities_detected"] = detect_v2(full) if v2 else detect_v1(full)
    return result
