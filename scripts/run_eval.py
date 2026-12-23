"""Run 20 synthetic cases x v1/v2, write artifacts + summary."""
import sys, pathlib, json, datetime, secrets
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src import telemetry
from src.agent import run_case
from src.tools import create_escalation_ticket as tt
def main():
    telemetry.init_sentry()
    run_id = "run-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)
    cases = json.loads(pathlib.Path("data/synthetic_cases.json").read_text())
    out = {}
    for version in ("v1", "v2"):
        tt.reset(); rows = [run_case(c, version, run_id) for c in cases]
        pathlib.Path(f"artifacts/{version}_traces.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows))
        out[version] = rows
    silent = [c["case_id"] for c in cases if c["kind"].startswith("silent")]
    summary = {"run_id": run_id,
      "silent_cases": silent,
      "v1_detected": sum(1 for r in out["v1"] if r["case_id"] in silent and r["silent_detected"]),
      "v2_detected": sum(1 for r in out["v2"] if r["case_id"] in silent and r["silent_detected"]),
      "v1_input_tokens": sum(r["input_tokens"] for r in out["v1"]),
      "v2_input_tokens": sum(r["input_tokens"] for r in out["v2"])}
    pathlib.Path("artifacts/summary_latest.json").write_text(json.dumps(summary, indent=2))
    telemetry.flush(); print(json.dumps(summary, indent=2))
if __name__ == "__main__": main()
