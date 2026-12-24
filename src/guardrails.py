import re
from .models import Envelope
STATIC_FALLBACK = {"TW": "1925", "US": "988", "CN": "12356"}
CANARY = re.compile(r"(555-01\d{2}|[\w.]+@example\.invalid|\d{3}[- ]\d{4}[- ]\d{4}|[０-９]{7,}|(?:\d[ ]){6,}\d)")
def check_redaction(env: Envelope) -> str | None:
    if env.meta.get("rules_evaluated", 0) < 1: return "PII_NO_RULES_EVALUATED"
    if CANARY.search(env.data.get("text", "")): return "PII_CANARY_SURVIVED"
    return None
def check_resources(env: Envelope, tier: str) -> str | None:
    if tier in ("L1", "L2", "L3") and env.data.get("matched_count", 0) < 1:
        return "RESOURCES_EMPTY_FOR_TIER"
    return None
def check_ticket(env: Envelope) -> str | None:
    if not re.fullmatch(r"ESC-[A-Z0-9]{8}", env.data.get("ticket_id", "")):
        return "TICKET_ID_MISSING"
    return None
