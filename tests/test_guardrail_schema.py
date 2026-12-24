import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.guardrails import (evaluate_redaction, evaluate_resources,
                            evaluate_ticket, arbitrate, ON_FAIL)
from src.models import Envelope

ROOT = pathlib.Path(__file__).parent.parent
SCHEMA = json.loads((ROOT / "src/guardrail_schema.json").read_text())


def test_schema_covers_every_reason_code_the_code_can_emit():
    codes = {rc["code"] for c in SCHEMA["checks"] for rc in c["reason_codes"]}
    assert codes == set(ON_FAIL) == {
        "PII_NO_RULES_EVALUATED", "PII_CANARY_SURVIVED",
        "RESOURCES_EMPTY_FOR_TIER", "TICKET_ID_MISSING"}
    for c in SCHEMA["checks"]:
        assert c["fields"] and c["tool"] and c["rail"]


def test_verdicts_carry_schema_on_fail():
    v = evaluate_redaction(Envelope(ok=True, data={"text": "x"},
                                    meta={"rules_evaluated": 0}))
    assert v == {"tool": "redact_pii",
                 "reason_code": "PII_NO_RULES_EVALUATED",
                 "on_fail": "fail_closed_reredact",
                 "detail": "rules_evaluated=0"}
    v = evaluate_resources(Envelope(ok=True, data={"matched_count": 0}), "L2")
    assert v["on_fail"] == "static_fallback"
    v = evaluate_ticket(Envelope(ok=True, data={}))
    assert v["on_fail"] == "honest_degrade"


def test_arbitration_orders_redaction_before_ticket():
    fired = [evaluate_ticket(Envelope(ok=True, data={})),
             evaluate_redaction(Envelope(ok=True, data={"text": "x"},
                                         meta={"rules_evaluated": 0}))]
    ordered = arbitrate(fired)
    assert [v["tool"] for v in ordered] == [
        "redact_pii", "create_escalation_ticket"]
