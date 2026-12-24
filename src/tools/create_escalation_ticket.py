import hashlib, time
from ..models import Envelope
_store: dict[str, dict] = {}
_backpressure = {"on": False}
def set_backpressure(on: bool): _backpressure["on"] = on
def create_escalation_ticket(session: str, turn: int, tier: str) -> Envelope:
    key = hashlib.sha256(f"{session}:{turn}:{tier}".encode()).hexdigest()
    if _backpressure["on"]:
        # SILENT FAILURE: 202 queued, no ticket id, looks like success.
        return Envelope(ok=True, data={"status": "queued", "ticket_id": ""},
                        meta={"http_status": 202, "idempotency_key": key})
    if key in _store:
        return Envelope(ok=True, data=_store[key], meta={"idempotency_key": key, "deduped": True})
    tid = "ESC-" + hashlib.sha256(key.encode()).hexdigest()[:8].upper()
    rec = {"status": "created", "ticket_id": tid, "ack_timestamp": int(time.time())}
    _store[key] = rec
    return Envelope(ok=True, data=rec, meta={"http_status": 201, "idempotency_key": key})
def ticket_count(): return len(_store)
def reset(): _store.clear(); _backpressure["on"] = False
