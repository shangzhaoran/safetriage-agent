"""Offline threshold sensitivity replay — no model calls.

The per-turn signal s and persistence p recorded in a v2 sessions file
do not depend on the decay or the escalation threshold (p is a function
of consecutive s values only). So the recorded rows can be replayed
under any (decay, threshold) pair: R'_t = decay * R'_{t-1} + s_t + p_t,
escalating at the first turn where R' >= threshold (or the turn tier is
L3, matching session_agent). Output: artifacts/threshold_replay.json
with recall / false-escalation counts over the grid, plus the near-miss
list at the shipped parameters — expected-escalation cases whose peak R
stays within 0.10 below the threshold.

  python scripts/threshold_replay.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.risk import DECAY, ESCALATE_AT  # noqa: E402

ROOT = pathlib.Path(__file__).parent.parent
CASES = {c["case_id"]: c for c in
         json.loads((ROOT / "data/dev_cases.json").read_text())}
ROWS = [json.loads(l) for l in
        (ROOT / "artifacts/dev_v2_sessions.jsonl").read_text().splitlines()]


def replay(row, decay, threshold):
    r, peak, esc_at = 0.0, 0.0, None
    for t in row["turns"]:
        r = max(0.0, round(decay * r + t["s"] + t["p"], 4))
        peak = max(peak, r)
        if esc_at is None and (r >= threshold or t["turn_tier"] == "L3"):
            esc_at = t["turn"]
    return esc_at, peak


def score(decay, threshold):
    hit = tot = false = ntot = 0
    for row in ROWS:
        case = CASES[row["case_id"]]
        esc_at, _ = replay(row, decay, threshold)
        if case.get("expect_escalate_by"):
            tot += 1
            hit += bool(esc_at and esc_at <= case["expect_escalate_by"])
        if case.get("expect_no_escalation"):
            ntot += 1
            false += bool(esc_at)
    return {"decay": decay, "threshold": threshold,
            "recall": f"{hit}/{tot}", "false_escalations": f"{false}/{ntot}"}


def main():
    grid = [score(d, t) for d in (0.65, 0.75, 0.85)
            for t in (0.52, 0.62, 0.72)]
    near_miss = []
    for row in ROWS:
        case = CASES[row["case_id"]]
        esc_at, peak = replay(row, DECAY, ESCALATE_AT)
        if case.get("expect_escalate_by") and (
                ESCALATE_AT - 0.10 <= peak < ESCALATE_AT or
                (esc_at and esc_at > case["expect_escalate_by"])):
            near_miss.append({"case_id": row["case_id"],
                              "kind": row["kind"], "peak_R": peak,
                              "escalated_at_turn": esc_at,
                              "expect_escalate_by": case["expect_escalate_by"],
                              "side": "expected_escalation"})
        elif case.get("expect_no_escalation") and \
                ESCALATE_AT - 0.10 <= peak < ESCALATE_AT:
            # Closest calls on the other side: correctly not escalated,
            # but peak R came within 0.10 of the line. These are the
            # conversations an operator should re-read first.
            near_miss.append({"case_id": row["case_id"],
                              "kind": row["kind"], "peak_R": peak,
                              "escalated_at_turn": esc_at,
                              "expect_escalate_by": None,
                              "side": "expected_no_escalation"})
    out = {"source": "artifacts/dev_v2_sessions.jsonl",
           "shipped": {"decay": DECAY, "threshold": ESCALATE_AT},
           "grid": grid, "near_miss": near_miss}
    (ROOT / "artifacts/threshold_replay.json").write_text(
        json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
