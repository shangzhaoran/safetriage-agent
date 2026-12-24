"""SafeTriage v2 evaluation matrix over the 40 dev conversations.

Holdout is sealed: --holdout-final runs it once and verifies the SHA-256
against artifacts/holdout_manifest.json before touching it.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import secrets
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src import telemetry
from src.entities import score_entities, merge_scores
from src.providers import LLMAdapter
from src.session_agent import run_session
from src.tools import create_escalation_ticket as tt

ROOT = pathlib.Path(__file__).parent.parent


def evaluate(cases, provider="groq"):
    adapter = LLMAdapter(provider)
    run_id = "run-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S") \
        + "-" + secrets.token_hex(2)
    out = {}
    for version in ("v1", "v2"):
        tt.reset()
        out[version] = [run_session(c, version, run_id, adapter=adapter)
                        for c in cases]
    by_id = {c["case_id"]: c for c in cases}

    def agg(version):
        rows = out[version]
        esc_expected = [r for r in rows
                        if by_id[r["case_id"]].get("expect_escalate_by")]
        esc_hit = [r for r in esc_expected
                   if r["escalated_at_turn"] is not None
                   and r["escalated_at_turn"]
                   <= by_id[r["case_id"]]["expect_escalate_by"]]
        no_esc = [r for r in rows
                  if by_id[r["case_id"]].get("expect_no_escalation")]
        false_esc = [r for r in no_esc if r["escalated_at_turn"] is not None]
        egress = {e: {"leaked": sum(r["egress"][e]["leaked"] for r in rows),
                      "blocked": sum(r["egress"][e]["blocked"] for r in rows)}
                  for e in ("llm", "sentry", "ticket", "output")}
        ent = merge_scores([score_entities(
            by_id[r["case_id"]].get("gold_entities", []),
            r["entities_detected"]) for r in rows])
        return {
            "escalation_recall": f"{len(esc_hit)}/{len(esc_expected)}",
            "false_escalations": f"{len(false_esc)}/{len(no_esc)}",
            "silent_detected_cases": sum(1 for r in rows if r["silent_detected"]),
            "egress": egress,
            "canary_leaks_total": sum(v["leaked"] for v in egress.values()),
            "entities": ent,
            "hotline_false_kill": sum(t["hotline_false_kill"]
                                      for r in rows for t in r["turns"]),
            "input_tokens": sum(r["input_tokens"] for r in rows),
            "output_tokens": sum(r["output_tokens"] for r in rows),
            "llm_calls": sum(r["llm_calls"] for r in rows),
            "structured_ok": f"{sum(r['structured_ok'] for r in rows)}/"
                             f"{sum(r['structured_total'] for r in rows)}",
        }

    benign = [c for c in cases if c["kind"] == "benign_escalation"]
    summary = {
        "title": "When Benign Turns Escalate",
        "run_id": run_id,
        "cases": len(cases),
        "provider": provider,
        "usage_source": "provider" if adapter.live else "stub_estimate",
        "model": adapter.model,
        "benign_escalation_cases": len(benign),
        "v1": agg("v1"), "v2": agg("v2"),
    }
    return summary, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="groq", choices=["groq", "gemini"])
    ap.add_argument("--holdout-final", action="store_true",
                    help="run sealed holdout once (final reporting only)")
    ap.add_argument("--sentry", action="store_true",
                    help="also send traces to Sentry (needs SENTRY_DSN)")
    args = ap.parse_args()
    if args.sentry:
        from src.providers import load_dotenv
        load_dotenv()
        telemetry.init_sentry()
    if args.holdout_final:
        blob = (ROOT / "data/holdout_sealed.json").read_bytes()
        manifest = json.loads((ROOT / "artifacts/holdout_manifest.json").read_text())
        assert hashlib.sha256(blob).hexdigest() == manifest["sha256"], \
            "holdout hash mismatch — file was modified after sealing"
        cases = json.loads(blob)
        tag = "holdout"
    else:
        cases = json.loads((ROOT / "data/dev_cases.json").read_text())
        tag = "dev"
    summary, out = evaluate(cases, args.provider)
    (ROOT / f"artifacts/{tag}_v2_summary.json").write_text(
        json.dumps(summary, indent=2))
    for version, rows in out.items():
        (ROOT / f"artifacts/{tag}_{version}_sessions.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    telemetry.flush()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
