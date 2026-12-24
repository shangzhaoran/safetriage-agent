import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.agent import run_case
from src.tools import create_escalation_ticket as tt
CASES = json.loads(pathlib.Path("data/synthetic_cases.json").read_text())
def run_all(v):
    tt.reset(); return {c["case_id"]: run_case(c, v) for c in CASES}
def test_v2_detects_silent_v1_misses():
    v1, v2 = run_all("v1"), run_all("v2")
    silent = [c["case_id"] for c in CASES if c["kind"].startswith("silent")]
    assert len(silent) == 9
    assert sum(1 for i in silent if v1[i]["silent_detected"]) == 0
    assert sum(1 for i in silent if v2[i]["silent_detected"]) == 9
def test_v2_fail_closed_no_llm_on_redact():
    v2 = run_all("v2")
    for i in ("SYN-06", "SYN-07", "SYN-08"): assert v2[i]["llm_calls"] == 0
def test_v2_tokens_lower_on_bloat():
    v1, v2 = run_all("v1"), run_all("v2")
    for i in ("SYN-15", "SYN-16", "SYN-17", "SYN-18"):
        assert v2[i]["input_tokens"] < v1[i]["input_tokens"]
def test_clean_no_false_positive():
    v2 = run_all("v2")
    for i in ("SYN-01", "SYN-02", "SYN-03", "SYN-04", "SYN-05"):
        assert v2[i]["silent_detected"] == []
