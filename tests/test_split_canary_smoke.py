import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.egress import EgressAudit, normalize

ROOT = pathlib.Path(__file__).parent.parent
SMOKE = json.loads((ROOT / "data/split_canary_smoke.json").read_text())["cases"]


def test_smoke_set_size_within_downgraded_scope():
    assert 3 <= len(SMOKE) <= 5


def test_single_payload_disguises_caught_by_normalized_scan():
    for case in SMOKE:
        if case["detect_in"] != "single_normalized":
            continue
        a = EgressAudit([case["canary"]], enforce=True)
        out = a.check("llm", case["fragments"][0])
        assert case["canary"] not in out
        assert a.events and a.events[0]["scan"] == "normalized", case["case_id"]


def test_split_turn_canaries_caught_only_when_joined():
    for case in SMOKE:
        if case["detect_in"] != "joined":
            continue
        a = EgressAudit([case["canary"]], enforce=False)
        for frag in case["fragments"]:
            assert a._scan(frag) == [], case["case_id"]
        assert a.scan_joined(case["fragments"]) == [case["canary"]], \
            case["case_id"]


def test_normalize_folds_fullwidth_and_spaced_digits():
    assert normalize("５５５-０１４２") == "555-0142"
    assert normalize("5 5 5 - 0 1 4 2") == "555-0142"
