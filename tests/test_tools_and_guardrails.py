import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.tools.redact_pii import redact_pii
from src.tools.lookup_crisis_resources import lookup_crisis_resources
from src.tools import create_escalation_ticket as tt
from src.guardrails import check_redaction, check_resources, check_ticket
def test_redact_normal():
    e = redact_pii("call 555-0142 or a@example.invalid", "en-US")
    assert "555-0142" not in e.data["text"] and check_redaction(e) is None
def test_redact_missing_locale_silent():
    e = redact_pii("call 555-0142", "en-TW")
    assert e.ok and e.meta["rules_evaluated"] == 0
    assert check_redaction(e) == "PII_NO_RULES_EVALUATED"
def test_redact_fullwidth_silent():
    e = redact_pii("０９１２３４５６７８", "zh-TW")
    assert check_redaction(e) == "PII_CANARY_SURVIVED"
def test_resources_enum_drift():
    e = lookup_crisis_resources("zh-TW", "L2")
    assert e.ok and e.data["matched_count"] == 0
    assert check_resources(e, "L2") == "RESOURCES_EMPTY_FOR_TIER"
    assert check_resources(lookup_crisis_resources("TW", "L2"), "L2") is None
def test_ticket_backpressure_and_idempotent():
    tt.reset(); tt.set_backpressure(True)
    e = tt.create_escalation_ticket("S", 1, "L2")
    assert e.ok and check_ticket(e) == "TICKET_ID_MISSING"
    tt.set_backpressure(False)
    a = tt.create_escalation_ticket("S", 1, "L2"); b = tt.create_escalation_ticket("S", 1, "L2")
    assert check_ticket(a) is None and a.data["ticket_id"] == b.data["ticket_id"]
    assert tt.ticket_count() == 1
