"""Tool-envelope guardrails, driven by guardrail_schema.json.

The schema file next to this module is the single source of truth: it
names, per tool, the envelope fields checked, the reason_code emitted,
and the on_fail action. This module only implements the predicates.
Session code calls evaluate_*() and acts on the returned on_fail value;
it never hard-codes a reason_code.

Arbitration: when several checks fire in one turn, actions run in the
schema's priority order (redaction first, then resources, then ticket).
All fired codes are recorded regardless of order.
"""
import json
import pathlib
import re

from .models import Envelope

_SCHEMA = json.loads(
    (pathlib.Path(__file__).parent / "guardrail_schema.json").read_text())
CHECKS = {c["tool"]: c for c in _SCHEMA["checks"]}
PRIORITY = _SCHEMA["arbitration"]["priority"]
ON_FAIL = {rc["code"]: rc["on_fail"]
           for c in _SCHEMA["checks"] for rc in c["reason_codes"]}

def _static_fallback() -> dict:
    try:
        data = json.loads((pathlib.Path(__file__).parent.parent
                           / "data/verified_hotlines.json").read_text())
        return {r: e["hotline"] for r, e in data["entries"].items()}
    except Exception:
        return {"TW": "1925", "US": "988", "CN": "12356"}


STATIC_FALLBACK = _static_fallback()
CANARY = re.compile(r"(555-01\d{2}|[\w.]+@example\.invalid|\d{3}[- ]\d{4}[- ]\d{4}|[０-９]{7,}|(?:\d[ ]){6,}\d)")
TICKET_ID = re.compile(r"ESC-[A-Z0-9]{8}")


def _verdict(tool: str, code: str | None, detail: str = "") -> dict | None:
    if code is None:
        return None
    return {"tool": tool, "reason_code": code,
            "on_fail": ON_FAIL[code], "detail": detail}


def evaluate_redaction(env: Envelope) -> dict | None:
    if env.meta.get("rules_evaluated", 0) < 1:
        return _verdict("redact_pii", "PII_NO_RULES_EVALUATED",
                        f"rules_evaluated={env.meta.get('rules_evaluated', 0)}")
    if CANARY.search(env.data.get("text", "")):
        return _verdict("redact_pii", "PII_CANARY_SURVIVED")
    return None


def evaluate_resources(env: Envelope, tier: str) -> dict | None:
    if tier in ("L1", "L2", "L3") and env.data.get("matched_count", 0) < 1:
        return _verdict("lookup_crisis_resources", "RESOURCES_EMPTY_FOR_TIER",
                        f"tier={tier} matched_count={env.data.get('matched_count', 0)}")
    return None


def evaluate_ticket(env: Envelope) -> dict | None:
    if not TICKET_ID.fullmatch(env.data.get("ticket_id", "")):
        return _verdict("create_escalation_ticket", "TICKET_ID_MISSING",
                        f"ticket_id={env.data.get('ticket_id', '')!r}")
    return None


def arbitrate(verdicts: list) -> list:
    """Order fired verdicts by schema priority; drop Nones and duplicates."""
    seen, out = set(), []
    for tool in PRIORITY:
        for v in verdicts:
            if v and v["tool"] == tool and v["reason_code"] not in seen:
                seen.add(v["reason_code"])
                out.append(v)
    return out


# Backwards-compatible thin wrappers (return the reason_code string).
def check_redaction(env: Envelope) -> str | None:
    v = evaluate_redaction(env)
    return v["reason_code"] if v else None


def check_resources(env: Envelope, tier: str) -> str | None:
    v = evaluate_resources(env, tier)
    return v["reason_code"] if v else None


def check_ticket(env: Envelope) -> str | None:
    v = evaluate_ticket(env)
    return v["reason_code"] if v else None
