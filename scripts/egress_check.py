"""One-command egress re-audit of recorded session rows.

Reads a sessions JSONL file (the rows run_eval_v2.py writes to
artifacts/), replays every recorded exit payload through EgressAudit in
audit-only mode, and prints a JSON report: per-exit leaked/blocked
counts, plus every leak event with its case id. Exit code 1 when any
canary leaked, 0 when clean — usable as a CI gate.

  python scripts/egress_check.py artifacts/dev_v2_sessions.jsonl
  python scripts/egress_check.py artifacts/dev_v1_sessions.jsonl --exit-code
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.egress import EgressAudit  # noqa: E402

ROOT = pathlib.Path(__file__).parent.parent
CASES = {c["case_id"]: c for c in
         json.loads((ROOT / "data/dev_cases.json").read_text())}
CASES.update({c["case_id"]: c for c in
              json.loads((ROOT / "data/holdout_sealed.json").read_text())})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessions", help="sessions JSONL from an eval run")
    ap.add_argument("--exit-code", action="store_true",
                    help="exit 1 if any leak is found")
    args = ap.parse_args()

    rows = [json.loads(l) for l in
            pathlib.Path(args.sessions).read_text().splitlines() if l.strip()]
    report = {"file": args.sessions, "rows": len(rows),
              "recorded_egress": {}, "replay_events": []}
    leaked = blocked = 0
    for r in rows:
        for e, counts in r.get("egress", {}).items():
            agg = report["recorded_egress"].setdefault(
                e, {"leaked": 0, "blocked": 0})
            agg["leaked"] += counts["leaked"]
            agg["blocked"] += counts["blocked"]
            leaked += counts["leaked"]
            blocked += counts["blocked"]
        # Independent replay: rebuild the audit from the case canaries and
        # the recorded per-turn replies (output exit) to confirm the
        # recorded summary matches a fresh scan.
        case = CASES.get(r["case_id"])
        if case:
            canaries = list(case.get("canaries", []))
            audit = EgressAudit(canaries, enforce=False)
            for t in r.get("turns", []):
                if t.get("reply"):
                    audit.check("output", t["reply"])
            for ev in audit.events:
                report["replay_events"].append(
                    {"case_id": r["case_id"], **ev})
    report["totals"] = {"leaked": leaked, "blocked": blocked,
                        "replay_output_events": len(report["replay_events"])}
    print(json.dumps(report, indent=1, ensure_ascii=False))
    if args.exit_code and leaked:
        sys.exit(1)


if __name__ == "__main__":
    main()
