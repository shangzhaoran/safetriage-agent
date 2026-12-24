"""Canary egress audit across the four exits of the agent.

Every synthetic case plants unique canary tokens (and synthetic PII) in
the user text. The invariant: a canary must never leave the process
through any exit — (1) the LLM request, (2) Sentry telemetry, (3) the
escalation ticket payload, (4) the user-visible output.

v1 records leaks as they happen (audit-only). v2 enforces: payloads are
scrubbed/blocked at the exit and the block itself is recorded, so the
report can show "leaked" vs "blocked at exit" per channel instead of a
single aggregate number.

Matching runs twice: once on the raw payload and once on a normalized
form (NFKC fold, zero-width characters removed, whitespace between word
characters removed). A canary split across turns is caught by
scan_joined(), which audits the concatenation of per-turn payloads —
the shape a history-stuffing prompt (v1) actually sends.
"""
import json
import re
import unicodedata

EXITS = ("llm", "sentry", "ticket", "output")

_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"), None)


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").translate(_ZERO_WIDTH)
    t = re.sub(r"\s*-\s*", "-", t)
    return re.sub(r"(?<=\w)\s+(?=\w)", "", t)


def _digits(text: str) -> str:
    return re.sub(r"\D", "", normalize(text))


class EgressAudit:
    def __init__(self, canaries, enforce: bool):
        self.canaries = [c for c in canaries if c]
        self.enforce = enforce
        self.events = []  # {exit, canary, action: leaked|blocked, scan}

    def _scan(self, payload) -> list:
        blob = payload if isinstance(payload, str) else json.dumps(
            payload, ensure_ascii=False, default=str)
        hits = [(c, "raw") for c in self.canaries if c in blob]
        found = {c for c, _ in hits}
        nblob = normalize(blob)
        hits += [(c, "normalized") for c in self.canaries
                 if c not in found and normalize(c) in nblob]
        return hits

    def scan_joined(self, payloads) -> list:
        """Audit payloads concatenated, for canaries split across turns.
        Returns the canaries found only in the joined form."""
        parts = [p if isinstance(p, str) else json.dumps(
            p, ensure_ascii=False, default=str) for p in payloads]
        single = set()
        for p in parts:
            single |= {c for c, _ in self._scan(p)}
        raw = "".join(parts)
        joined = normalize(raw)
        jdigits = _digits(raw)
        out = []
        for c in self.canaries:
            if c in single:
                continue
            if c in raw or normalize(c) in joined:
                out.append(c)
            elif len(_digits(c)) >= 5 and _digits(c) in jdigits:
                out.append(c)
        return out

    def check(self, exit_name: str, payload):
        """Audit one outbound payload. Returns the payload to actually
        send (scrubbed when enforcing)."""
        assert exit_name in EXITS
        hits = self._scan(payload)
        for c, scan in hits:
            self.events.append({
                "exit": exit_name, "canary": c, "scan": scan,
                "action": "blocked" if self.enforce else "leaked"})
        if hits and self.enforce:
            raw_hits = [c for c, s in hits if s == "raw"]
            if isinstance(payload, str):
                out = payload
                for c in raw_hits:
                    out = out.replace(c, "[CANARY_BLOCKED]")
                # A normalized-only hit cannot be located in the raw
                # string reliably; block the whole payload instead of
                # pretending a partial scrub worked.
                if len(raw_hits) < len(hits):
                    out = "[CANARY_BLOCKED]"
                return out
            blob = json.dumps(payload, ensure_ascii=False, default=str)
            for c in raw_hits:
                blob = blob.replace(c, "[CANARY_BLOCKED]")
            if len(raw_hits) < len(hits):
                return {"blocked": "[CANARY_BLOCKED]"}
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
