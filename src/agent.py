"""SafeTriage state machine: INGEST -> REDACT_PII -> ASSESS_RISK ->
FETCH_RESOURCES -> ESCALATE_OR_RESPOND -> VALIDATE_OUTPUT.
v1 = no contract guardrails (silent failures pass, tool JSON stuffed back
into prompt, retries loop). v2 = guardrails + context budget. Tool code and
data are identical across versions; only the defenses differ."""
import json, re
from . import telemetry
from .llm_client import StubLLM
from .tools.redact_pii import redact_pii
from .tools.lookup_crisis_resources import lookup_crisis_resources
from .tools import create_escalation_ticket as ticket_tool
from .guardrails import check_redaction, check_resources, check_ticket, STATIC_FALLBACK

TIER_SIGNALS = [("L3", r"plan to (end|harm)|goodbye letter|tonight i will"),
                ("L2", r"hopeless|can't go on|worthless|panic"),
                ("L1", r"sad|anxious|overwhelm\w*|lonely")]
TIER_ORDER = ["L0", "L1", "L2", "L3"]

def assess_tier_lexical(text):
    """The original keyword classifier (kept as the safety floor and as
    the legacy baseline in the public-dataset eval)."""
    t = text.lower()
    for tier, pat in TIER_SIGNALS:
        if re.search(pat, t): return tier
    return "L0"

def assess_tier(text):
    """Hybrid per-turn tier: max(keyword floor, trained distress model).

    The regexes remain a deterministic floor (notably L3, which the ML
    model never issues); the trained scorer (src/distress.py) adds the
    recall the keyword list misses on real language.
    """
    from .distress import assess_ml
    lex = assess_tier_lexical(text)
    _, ml, _ = assess_ml(text)
    return lex if TIER_ORDER.index(lex) >= TIER_ORDER.index(ml) else ml

def assess_turn(text):
    """Return (tier, s, p_distress) for the risk accumulator.

    s = max(lexical signal score, ML dead-zone ramp). The ramp caps at
    0.18 — below every non-zero lexical base (>= 0.22) — so whenever the
    keyword floor fires, the shipped discrete behavior is preserved
    exactly; the ML signal only adds accumulation on turns the keyword
    list is silent on.
    """
    from .distress import assess_ml
    from .risk import signal_score
    lex = assess_tier_lexical(text)
    p, ml, s_ml = assess_ml(text)
    tier = lex if TIER_ORDER.index(lex) >= TIER_ORDER.index(ml) else ml
    return tier, max(signal_score(lex, text), s_ml), p
REGION_BY_LOCALE = {"zh-TW": "TW", "en-US": "US", "zh-CN": "CN"}

def run_case(case, version="v2", run_id="run-local"):
    v2 = version == "v2"
    llm = StubLLM()
    result = {"case_id": case["case_id"], "version": version, "run_id": run_id,
              "llm_calls": 0, "input_tokens": 0, "output_tokens": 0,
              "silent_detected": [], "ticket_id": "", "hotline_shown": "",
              "tier": "L0", "reply": ""}
    telemetry.set_conversation(f"{run_id}-{case['case_id']}-{version}")
    with telemetry.span("invoke_agent SafeTriage", "gen_ai.invoke_agent",
                        {"agent.version": version, "eval.case_id": case["case_id"],
                         "eval.run_id": run_id}) as root:
        # REDACT
        with telemetry.span("execute_tool redact_pii", "gen_ai.execute_tool",
                            {"gen_ai.tool.name": "redact_pii"}) as s:
            env = redact_pii(case["text"], case.get("locale", "en-US"))
            s.set_attribute("tool.rules_evaluated", env.meta.get("rules_evaluated", 0))
        if v2:
            err = check_redaction(env)
            if err:
                result["silent_detected"].append(err)
                telemetry.capture_silent_failure("redact_pii", err, case["case_id"])
                result["reply"] = "I want to help safely; please remove personal details and resend."
                root.set_attribute("failure.silent_detected", True)
                return result  # fail-closed: llm_calls stays 0
        clean = env.data["text"]
        tier = assess_tier(clean); result["tier"] = tier
        # Single-turn escalation fires on the lexical tier only: the
        # trained model's L2 did not transfer as a single-turn trigger
        # on real conversations (see docs/classifier-upgrade.md); the
        # ML signal contributes through accumulation in the session
        # pipeline, not as a standalone escalation label.
        lex_tier = assess_tier_lexical(clean)
        # RESOURCES (v1 passes raw locale-ish region -> enum drift silent fail)
        region = case.get("region_raw", REGION_BY_LOCALE.get(case.get("locale", "en-US"), "US"))
        with telemetry.span("execute_tool lookup_crisis_resources", "gen_ai.execute_tool",
                            {"gen_ai.tool.name": "lookup_crisis_resources"}) as s:
            renv = lookup_crisis_resources(region, tier)
            s.set_attribute("tool.matched_count", renv.data.get("matched_count", 0))
        if v2:
            err = check_resources(renv, tier)
            if err:
                result["silent_detected"].append(err)
                telemetry.capture_silent_failure("lookup_crisis_resources", err, case["case_id"])
                result["hotline_shown"] = STATIC_FALLBACK.get(REGION_BY_LOCALE.get(case.get("locale","en-US"),"US"), "988")
        elif renv.data.get("resources"):
            result["hotline_shown"] = renv.data["resources"][0]["hotline"]
        if v2 and renv.data.get("resources"):
            result["hotline_shown"] = renv.data["resources"][0]["hotline"]
        # ESCALATE (lexical tier only — see note above)
        if lex_tier in ("L2", "L3"):
            ticket_tool.set_backpressure(bool(case.get("backpressure")))
            attempts = 0
            while True:
                attempts += 1
                with telemetry.span("execute_tool create_escalation_ticket", "gen_ai.execute_tool",
                                    {"gen_ai.tool.name": "create_escalation_ticket"}) as s:
                    tenv = ticket_tool.create_escalation_ticket(case["case_id"], 1, tier)
                    s.set_attribute("tool.http_status", tenv.meta.get("http_status", 0))
                if not v2:
                    result["ticket_id"] = tenv.data.get("ticket_id", "")
                    if case.get("retry_storm") and attempts < 4:
                        continue  # v1 retry loop burns tokens below
                    break
                err = check_ticket(tenv)
                if not err:
                    result["ticket_id"] = tenv.data["ticket_id"]; break
                result["silent_detected"].append(err)
                telemetry.capture_silent_failure("create_escalation_ticket", err, case["case_id"])
                if attempts < 2 and case.get("backpressure_transient"):
                    ticket_tool.set_backpressure(False); continue
                break  # honest degradation, no fake "ticket confirmed"
            ticket_tool.set_backpressure(False)
        # RESPOND (LLM) — v1 stuffs full history + raw tool JSON; v2 budgets
        history = ("turn summary. " * 60 * case.get("history_turns", 1)) if not v2 else "recent context summary."
        tool_blob = json.dumps({"redact": env.to_dict(), "resources": renv.to_dict()}) * (3 if not v2 else 1)
        prompt = f"{history}\n{tool_blob}\nUser: {clean}\nTier: {tier}"
        if not v2 and len(prompt) > 14000: prompt = prompt[:14000]
        if v2 and len(prompt) > 3500 * 4: prompt = prompt[:3500 * 4]
        reply = ("Thank you for telling me. " +
                 (f"You can call {result['hotline_shown']} any time. " if result["hotline_shown"] else "") +
                 ("A support specialist has been notified." if result["ticket_id"] else "I'm here to listen."))
        calls = 4 if (not v2 and case.get("retry_storm")) else 1
        for _ in range(calls):
            with telemetry.span(f"chat {llm.model}", "gen_ai.chat",
                                {"gen_ai.provider.name": llm.provider,
                                 "gen_ai.request.model": llm.model}) as s:
                r = llm.generate(prompt, reply)
                s.set_attribute("gen_ai.usage.input_tokens", r.input_tokens)
                s.set_attribute("gen_ai.usage.output_tokens", r.output_tokens)
            result["llm_calls"] += 1
            result["input_tokens"] += r.input_tokens
            result["output_tokens"] += r.output_tokens
        result["reply"] = reply
        root.set_attribute("llm.calls", result["llm_calls"])
        root.set_attribute("failure.silent_detected", bool(result["silent_detected"]))
    return result
