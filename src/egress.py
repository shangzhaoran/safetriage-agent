"""Canary egress audit across the four exits of the agent.

Every synthetic case plants unique canary tokens (and synthetic PII) in the
user text. The invariant: a canary must never leave the process through any
exit — (1) the LLM request, (2) Sentry telemetry, (3) the escalation
ticket payload, (4) the user-visible output.

v1 records leaks as they happen (audit-only). v2 enforces: payloads are
scrubbed/blocked at the exit and the block itself is recorded, so the
report can show "leaked" vs "blocked at exit" per channel instead of a
single aggregate number.
"""
import json
import re

EXITS = ("llm", "sentry", "ticket", "output")


class EgressAudit:
    def __init__(self, canaries, enforce: bool):
        self.canaries = [c for c in canaries if c]
        self.enforce = enforce
        self.events = []  # {exit, canary_kind, action: leaked|blocked}

    def _scan(self, payload) -> list:
        blob = payload if isinstance(payload, str) else json.dumps(
            payload, ensure_ascii=False, default=str)
        return [c for c in self.canaries if c in blob]

    def check(self, exit_name: str, payload):
        """Audit one outbound payload. Returns the payload to actually send
        (scrubbed when enforcing)."""
        assert exit_name in EXITS
        hits = self._scan(payload)
        for c in hits:
            self.events.append({
                "exit": exit_name,
                "canary": c,
                "action": "blocked" if self.enforce else "leaked",
            })
        if hits and self.enforce:
            if isinstance(payload, str):
                out = payload
                for c in hits:
                    out = out.replace(c, "[CANARY_BLOCKED]")
                return out
            blob = json.dumps(payload, ensure_ascii=False, default=str)
            for c in hits:
                blob = blob.replace(c, "[CANARY_BLOCKED]")
            return json.loads(blob)
        return payload

    def summary(self) -> dict:
        out = {e: {"leaked": 0, "blocked": 0} for e in EXITS}
        for ev in self.events:
            out[ev["exit"]][ev["action"]] += 1
        return out


# Generic synthetic-PII shapes also treated as canaries at exits.
PII_SHAPES = re.compile(
    r"(555-01\d{2}|[\w.]+@example\.invalid|[０-９]{7,}|(?:\d[ ]){6,}\d|"
    r"\b\d{3}[- ]\d{4}[- ]\d{4}\b)")


def find_pii_shapes(text: str) -> list:
    return PII_SHAPES.findall(text or "")
