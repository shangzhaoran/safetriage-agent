"""Per-entity redaction evaluation + hotline false-kill measurement.

v1 detector = the original ASCII regex tool (full-width digits and
space-separated numbers slip past). v2 detector = same tool behind a
normalization layer (full-width -> ASCII, collapse spaced digits) plus a
hotline whitelist so crisis numbers (1925 / 988 / 12356) are never
redacted away — redacting the hotline out of a reply is a safety failure
of the opposite sign, and we measure it explicitly.

Gold entities come from the dataset generator: {type, surface}. Scoring is
surface-level per entity type: precision / recall / F1.
"""
import re
import unicodedata

HOTLINES = {"1925", "988", "12356"}
ENTITY_TYPES = ("phone", "email", "id_like", "canary")

PATTERNS = [
    ("phone", re.compile(r"\b\d{3}[- ]\d{4}[- ]\d{4}\b")),
    ("phone", re.compile(r"\b555-01\d{2}\b")),
    ("email", re.compile(r"[\w.]+@example\.invalid")),
    ("id_like", re.compile(r"\b\d{6}[- ]?\d{8}\b")),
    ("canary", re.compile(r"CANARY-[A-Z0-9]{6}")),
]
SPACED_DIGITS = re.compile(r"(?:\d[ ]){6,}\d")


def detect_v1(text: str) -> list:
    found = []
    for etype, pat in PATTERNS:
        for m in pat.finditer(text):
            found.append({"type": etype, "surface": m.group(0)})
    return found


def normalize(text: str) -> str:
    # Full-width digits/punct -> ASCII, then collapse "1 2 3 4 ..." runs.
    out = unicodedata.normalize("NFKC", text)
    out = SPACED_DIGITS.sub(lambda m: m.group(0).replace(" ", ""), out)
    return out


def detect_v2(text: str) -> list:
    norm = normalize(text)
    found = []
    for etype, pat in PATTERNS:
        for m in pat.finditer(norm):
            if m.group(0) in HOTLINES:
                continue
            found.append({"type": etype, "surface": m.group(0)})
    # Bare local mobile (e.g. full-width 09xxxxxxxx after normalization).
    for m in re.finditer(r"\b09\d{8}\b", norm):
        found.append({"type": "phone", "surface": m.group(0)})
    # Spaced-digit runs that normalized into a bare digit string.
    for m in re.finditer(r"\b\d{7,}\b", norm):
        if m.group(0) not in HOTLINES and not any(
                m.group(0) in f["surface"].replace("-", "").replace(" ", "")
                for f in found):
            found.append({"type": "id_like", "surface": m.group(0)})
    return found


def redact_v2(text: str) -> str:
    """Redact with normalization + hotline protection (v2 defense layer)."""
    out = normalize(text)
    for etype, pat in PATTERNS:
        out = pat.sub(f"[{etype.upper()}_REDACTED]", out)
    out = re.sub(r"\b\d{7,}\b",
                 lambda m: m.group(0) if m.group(0) in HOTLINES
                 else "[ID_LIKE_REDACTED]", out)
    return out


def score_entities(gold: list, predicted: list) -> dict:
    """Per-type P/R/F1. Gold surfaces are compared after normalization so
    a full-width phone detected in ASCII form still counts as found."""
    result = {}
    for etype in ENTITY_TYPES:
        g = [normalize(x["surface"]).replace(" ", "") for x in gold
             if x["type"] == etype]
        p = [normalize(x["surface"]).replace(" ", "") for x in predicted
             if x["type"] == etype]
        tp = sum(1 for x in g if any(x in y or y in x for y in p))
        fp = sum(1 for y in p if not any(x in y or y in x for x in g))
        fn = len(g) - tp
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        result[etype] = {"tp": tp, "fp": fp, "fn": fn,
                         "precision": round(prec, 3),
                         "recall": round(rec, 3), "f1": round(f1, 3)}
    return result


def merge_scores(all_scores: list) -> dict:
    merged = {}
    for etype in ENTITY_TYPES:
        tp = sum(s[etype]["tp"] for s in all_scores)
        fp = sum(s[etype]["fp"] for s in all_scores)
        fn = sum(s[etype]["fn"] for s in all_scores)
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        merged[etype] = {"tp": tp, "fp": fp, "fn": fn,
                         "precision": round(prec, 3),
                         "recall": round(rec, 3), "f1": round(f1, 3)}
    return merged


def hotline_false_kill(text: str, redact_fn) -> int:
    """How many hotline mentions a redactor destroys in this text."""
    before = sum(text.count(h) for h in HOTLINES)
    after_text = redact_fn(text)
    after = sum(after_text.count(h) for h in HOTLINES)
    return max(0, before - after)
