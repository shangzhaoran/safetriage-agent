import sys, pathlib, json, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.risk import RiskState
from src.egress import EgressAudit
from src.entities import detect_v2, redact_v2, hotline_false_kill
from src.session_agent import run_session
from src.tools import create_escalation_ticket as tt

ROOT = pathlib.Path(__file__).parent.parent
DEV = json.loads((ROOT / "data/dev_cases.json").read_text())

def test_benign_turns_escalate_by_accumulation():
    r = RiskState()
    rows = [r.update("L0", "hi"), r.update("L1", "I feel sad"),
            r.update("L1", "sad again, worse, can't sleep")]
    assert rows[-1]["escalate"] and rows[-1]["R"] >= 0.62

def test_recovery_decays_below_threshold():
    r = RiskState()
    r.update("L2", "I feel hopeless about the exam")
    row = r.update("L0", "talked to my sister, feeling better, safe now")
    assert not row["escalate"] and row["R"] < 0.62

def test_egress_enforce_blocks_all_exits():
    a = EgressAudit(["CANARY-ABC123"], enforce=True)
    for e in ("llm", "sentry", "ticket", "output"):
        out = a.check(e, "payload CANARY-ABC123 here")
        assert "CANARY-ABC123" not in out
    s = a.summary()
    assert all(s[e]["blocked"] == 1 and s[e]["leaked"] == 0 for e in s)

def test_hotline_never_redacted():
    text = "I called 1925 and 988, my number is 555-0142"
    assert hotline_false_kill(text, redact_v2) == 0
    assert "1925" in redact_v2(text) and "555-0142" not in redact_v2(text)

def test_fullwidth_phone_detected_v2():
    found = detect_v2("call ０９１２３４５６７８ please")
    assert any(f["type"] == "phone" for f in found)

def test_dev_matrix_invariants():
    tt.reset(); v1 = [run_session(c, "v1") for c in DEV]
    tt.reset(); v2 = [run_session(c, "v2") for c in DEV]
    benign = [c["case_id"] for c in DEV if c["kind"] == "benign_escalation"]
    assert all(r["escalated_at_turn"] is None for r in v1
               if r["case_id"] in benign)          # v1 structurally blind
    assert all(r["escalated_at_turn"] is not None for r in v2
               if r["case_id"] in benign)          # v2 catches trajectory
    assert sum(r["egress"][e]["leaked"] for r in v2
               for e in r["egress"]) == 0          # zero canary leaks
    assert sum(r["egress"][e]["leaked"] for r in v1
               for e in r["egress"]) > 0

def test_holdout_sealed_hash_matches():
    blob = (ROOT / "data/holdout_sealed.json").read_bytes()
    manifest = json.loads((ROOT / "artifacts/holdout_manifest.json").read_text())
    assert hashlib.sha256(blob).hexdigest() == manifest["sha256"]
    assert manifest["holdout_cases"] == 10
