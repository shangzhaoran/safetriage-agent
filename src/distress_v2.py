"""Trained distress scorer v2 — two-corpus blend, stdlib inference.

Two logistic-regression models (word (1,2)-gram + char_wb (3,5)-gram
TF-IDF blocks, each block L2-normalized separately, exactly as
sklearn's FeatureUnion pipeline produced them):

  M_G  trained on GoEmotions (internalizing-distress label, as v1)
  M_D  trained on Dreaddit (binary stress label)

Each model's raw logit is Platt-calibrated on a held-out calibration
half of its own dev split, then prior-shifted in logit space to a
declared deployment prior pi_0 = 0.15. The blend runs in
prior-adjusted logit space with weights w_G = 0.6 / w_D = 0.4 and
weight renormalization for M_D's short-turn guard:
wD_eff = 0.4 * min(1, n_matched_D / 5), wG_eff = 1 - wD_eff, where
n_matched_D counts turn tokens present in M_D's word vocabulary (a
turn with no Dreaddit-vocab evidence drops M_D out instead of being
dragged toward the prior).

Thresholds (tau_0, tau_1, tier_l1_cut, s_max) were frozen from dev
data of the two training corpora only — tau_1 by an LR+ >= 12 rule,
the L1 cut by Youden's J, s_max by correlated stream simulation —
before ESConv was re-run. Design record: docs/benchmark-targets.md,
docs/classifier-v2.md. Training: scripts/train_distress_v2.py.
scikit-learn is a training-only dependency; this module is stdlib.
"""
import json
import math
import pathlib
import re

_MODEL = None
_TOKEN = re.compile(r"\b\w\w+\b")
_ARTIFACTS = re.compile(
    r"http\S+|www\.\S+|\br/\w+|\bu/\w+|&gt;|&lt;|&amp;|&quot;|&#39;")
_PLACEHOLDER = re.compile(r"\[NAME\]|\[RELIGION\]|\[GROUP\]")


def _load():
    global _MODEL
    if _MODEL is None:
        path = pathlib.Path(__file__).parent / "distress_model_v2.json"
        _MODEL = json.loads(path.read_text())
    return _MODEL


_CUES = {"not", "no", "never", "none", "nothing", "nobody", "neither",
         "nor", "without", "cannot", "cant", "wont", "dont", "isnt"}
_CONTRAST = {"but", "yet", "though", "although", "however", "except",
             "still"}
_TOK = re.compile(r"[a-z]+(?:'[a-z]+)?|[^\w\s]")


def _mark_negation(text):
    # Must match scripts/train_distress_v2.py exactly.
    out, scope = [], 0
    for tok in _TOK.findall(text):
        if not tok[0].isalpha():
            scope = 0
            out.append(tok)
        elif tok in _CONTRAST:
            scope = 0
            out.append(tok)
        elif tok in _CUES or tok.endswith("n't"):
            scope = 3
            out.append(tok)
        elif scope > 0:
            out.append("NOT_" + tok)
            scope -= 1
        else:
            out.append(tok)
    return " ".join(out)


def _clean(text):
    # Must match scripts/train_distress_v2.py clean() exactly.
    text = _ARTIFACTS.sub(" ", str(text))
    text = _PLACEHOLDER.sub(" ", text)
    return _mark_negation(text.lower())


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else \
        math.exp(z) / (1.0 + math.exp(z))


def _logit(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _block_score(counts, vocab, idf, coef):
    """Sublinear TF-IDF block score, L2-normalized within the block."""
    if not counts:
        return 0.0
    norm = math.sqrt(sum(((1 + math.log(c)) * idf[j]) ** 2
                         for j, c in counts.items()))
    if norm == 0:
        return 0.0
    return sum(coef[j] * (1 + math.log(c)) * idf[j] / norm
               for j, c in counts.items())


def _model_raw_logit(sub, text):
    cleaned = _clean(text)
    tokens = _TOKEN.findall(cleaned)
    # word block: unigrams + bigrams over \b\w\w+\b tokens
    wcounts = {}
    for n in (1, 2):
        for i in range(len(tokens) - n + 1):
            j = sub["word_vocab"].get(" ".join(tokens[i:i + n]))
            if j is not None:
                wcounts[j] = wcounts.get(j, 0) + 1
    # char_wb block: per whitespace-delimited word, pad with one
    # space on each side, take char 3..5-grams (sklearn char_wb).
    ccounts = {}
    for w in cleaned.split():
        padded = " " + w + " "
        for n in (3, 4, 5):
            for i in range(len(padded) - n + 1):
                j = sub["char_vocab"].get(padded[i:i + n])
                if j is not None:
                    ccounts[j] = ccounts.get(j, 0) + 1
    return (sub["intercept"]
            + _block_score(wcounts, sub["word_vocab"],
                           sub["word_idf"], sub["word_coef"])
            + _block_score(ccounts, sub["char_vocab"],
                           sub["char_idf"], sub["char_coef"]))


def _shifted_z(sub, text):
    z = _model_raw_logit(sub, text)
    p_cal = _sigmoid(sub["platt_a"] * z + sub["platt_b"])
    return _logit(p_cal) - _logit(sub["prior"]) + _logit(_load()["pi_0"])


def distress_p2(text):
    """Blended, prior-adjusted distress probability for one turn."""
    m = _load()
    z_g = _shifted_z(m["models"]["G"], text)
    z_d = _shifted_z(m["models"]["D"], text)
    tokens = _TOKEN.findall(_clean(text))
    vocab_d = m["models"]["D"]["word_vocab"]
    n_match = sum(1 for tok in tokens if tok in vocab_d)
    w_d = m["w_d"] * min(1.0, n_match / 5)
    w_g = 1.0 - w_d
    return _sigmoid(w_g * z_g + w_d * z_d)


def ml_tier2(p):
    m = _load()
    if p >= m["tau_1"]:
        return "L2"
    if p >= m["tier_l1_cut"]:
        return "L1"
    return "L0"


def ml_signal2(p):
    """Dead-zone ramp into the risk accumulator (v2 parameters)."""
    m = _load()
    if p < m["tau_0"]:
        return 0.0
    frac = min(1.0, (p - m["tau_0"]) / (m["tau_1"] - m["tau_0"]))
    return round(m["s_max"] * frac, 4)


def assess_ml2(text):
    """Return (p, ml_tier, s_ml) under the v2 blend."""
    p = distress_p2(text)
    return p, ml_tier2(p), ml_signal2(p)


def assess_turn2(text):
    """(tier, s, p) mirroring src.agent.assess_turn with the v2 scorer:
    s = max(lexical signal score, v2 ramp); tier = max(lexical, ML)."""
    from .agent import assess_tier_lexical, TIER_ORDER
    from .risk import signal_score
    lex = assess_tier_lexical(text)
    p, ml, s_ml = assess_ml2(text)
    tier = lex if TIER_ORDER.index(lex) >= TIER_ORDER.index(ml) else ml
    return tier, max(signal_score(lex, text), s_ml), p
