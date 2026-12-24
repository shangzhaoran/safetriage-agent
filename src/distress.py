"""Trained distress scorer — pure-stdlib inference over exported weights.

Replaces the keyword-only tier signal. A logistic-regression model over
word (1,2)-gram TF-IDF features, trained on GoEmotions (Demszky et al.
2020) with the label mapping and calibration frozen in
scripts/train_distress_model.py (thresholds derived from the GoEmotions
dev split only, before any ESConv run). scikit-learn is a training-only
dependency; this module reproduces its TF-IDF + LR pipeline exactly with
the standard library so the runtime stays dependency-free.

Outputs per turn:
  p        calibrated P(internalizing distress)
  ml_tier  L2 if p >= tau_1, L1 if p >= tier_l1_cut, else L0
           (single-turn cuts, decoupled from the accumulator floor)
  s_ml     dead-zone ramp into the risk accumulator:
           0 below tau_0, linear to s_max at tau_1. A single ML-only
           turn can never reach the 0.62 escalation threshold.

Design record: docs/classifier-upgrade.md (Gemini/Antigravity
consultation rounds 1-2, audited).
"""
import json
import math
import pathlib
import re

_MODEL = None
_TOKEN = re.compile(r"\b\w\w+\b")
_URL = re.compile(r"http\S+|www\.\S+")
_PLACEHOLDER = re.compile(r"\[NAME\]|\[RELIGION\]|\[GROUP\]")


def _load():
    global _MODEL
    if _MODEL is None:
        path = pathlib.Path(__file__).parent / "distress_model.json"
        _MODEL = json.loads(path.read_text())
    return _MODEL


def _clean(text):
    # Must match scripts/train_distress_model.py clean() exactly.
    text = _URL.sub(" ", text)
    text = _PLACEHOLDER.sub(" ", text)
    return text.lower()


def distress_p(text):
    """Calibrated distress probability for one turn (stdlib only)."""
    m = _load()
    vocab, idf, coef = m["vocab"], m["idf"], m["coef"]
    tokens = _TOKEN.findall(_clean(text))
    counts = {}
    for n in (1, 2):
        for i in range(len(tokens) - n + 1):
            j = vocab.get(" ".join(tokens[i:i + n]))
            if j is not None:
                counts[j] = counts.get(j, 0) + 1
    if not counts:
        logit = m["intercept"]
    else:
        norm = math.sqrt(sum(((1 + math.log(c)) * idf[j]) ** 2
                             for j, c in counts.items()))
        logit = m["intercept"] + sum(
            coef[j] * (1 + math.log(c)) * idf[j] / norm
            for j, c in counts.items())
    z = logit / m["temperature"]
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else \
        math.exp(z) / (1.0 + math.exp(z))


def ml_tier(p):
    m = _load()
    if p >= m["tau_1"]:
        return "L2"
    if p >= m["tier_l1_cut"]:
        return "L1"
    return "L0"


def ml_signal(p):
    """Dead-zone ramp: continuous s for the risk accumulator."""
    m = _load()
    if p < m["tau_0"]:
        return 0.0
    frac = min(1.0, (p - m["tau_0"]) / (m["tau_1"] - m["tau_0"]))
    return round(m["s_max"] * frac, 4)


def assess_ml(text):
    """Return (p, ml_tier, s_ml) for one turn."""
    p = distress_p(text)
    return p, ml_tier(p), ml_signal(p)
