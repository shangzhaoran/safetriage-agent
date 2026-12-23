import re, hashlib
from ..models import Envelope
# Synthetic-data redactor. Realistic silent failure: full-width digits and
# space-separated numbers slip past ASCII regexes; missing locale pack
# returns ok=True with zero rules evaluated.
PATTERNS = [
    ("phone", re.compile(r"\b\d{3}[- ]\d{4}[- ]\d{4}\b")),
    ("phone_us", re.compile(r"\b555-01\d{2}\b")),
    ("email", re.compile(r"[\w.]+@example\.invalid")),
    ("id_like", re.compile(r"\b\d{6}[- ]?\d{8}\b")),
]
LOCALE_PACKS = {"en-US", "zh-CN", "zh-TW"}
def redact_pii(text: str, locale: str = "en-US") -> Envelope:
    if locale not in LOCALE_PACKS:
        # SILENT FAILURE: success envelope, no rules ran, text untouched.
        return Envelope(ok=True, data={"text": text, "redactions": 0},
                        meta={"rules_evaluated": 0, "engine_checksum": ""})
    out, n = text, 0
    for name, pat in PATTERNS:
        out, k = pat.subn(f"[{name.upper()}_REDACTED]", out); n += k
    return Envelope(ok=True, data={"text": out, "redactions": n},
                    meta={"rules_evaluated": len(PATTERNS),
                          "engine_checksum": hashlib.sha256(b"redact-v1").hexdigest()[:12]})
