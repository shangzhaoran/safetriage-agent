"""Train the distress scorer that upgrades SafeTriage's tier classifier.

Design (Gemini/Antigravity consultation round 1, 2026-12-24, audited and
amended by Muse — see docs/classifier-upgrade.md):

  - Corpus: GoEmotions (Demszky et al. 2020), official train/dev/test
    splits, downloaded from google-research/goemotions.
  - Binary target: internalizing distress vs everything else.
      y=1: any of {sadness, grief, fear, nervousness, remorse} and no
           conflicting positive-affect label {joy, amusement, excitement,
           gratitude, love, pride, relief}.
      y=0: labels entirely within {neutral, approval, curiosity,
           gratitude, admiration, joy, amusement, excitement, love,
           optimism, pride, relief, caring, realization, anger,
           annoyance, disgust, disapproval} (anger etc. are explicitly
           negative: angry != distressed).
      Rows outside both rules are dropped (ambiguous: disappointment /
      embarrassment / confusion / desire / surprise only, or conflicts).
  - Features: word n-grams (1,2), min_df=3, max 25k, sublinear TF-IDF.
  - Model: L2 logistic regression; C picked on DEV by log-loss.
  - Calibration: temperature scaling fitted on DEV (NLL).
  - Thresholds frozen from DEV only, before ESConv is ever run:
      tau_0 = 95th percentile of calibrated p over dev neutral-only rows
      tau_1 = smallest dev threshold reaching precision >= 0.85
              (fallback 0.90); doubles as the L2 tier cut.
      tier_l1_cut = dev F1-optimal threshold (round-2 adjudication:
              the single-turn L1 cut is decoupled from tau_0, which is
              only the accumulator's noise floor).
      s_max = 0.18 (round-2 adjudication: with the proportional
              persistence bonus, sustained p ~= 0.49 crosses 0.62;
              noise-level turns cannot drift there).
  - Output: src/distress_model.json — plain weights for stdlib inference
    (src/distress.py). scikit-learn is a TRAINING-only dependency
    (pyproject [train] extra); the runtime stays stdlib-only.

Usage:
  .venv/bin/python scripts/train_distress_model.py
Writes src/distress_model.json + artifacts/distress_training.json.
"""
import json, math, pathlib, re, sys

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, log_loss,
                             roc_auc_score)

ROOT = pathlib.Path(__file__).parent.parent
DATA = ROOT / "data" / "public" / "goemotions"

POS = {"sadness", "grief", "fear", "nervousness", "remorse"}
POS_AFFECT = {"joy", "amusement", "excitement", "gratitude", "love",
              "pride", "relief"}
NEG = {"neutral", "approval", "curiosity", "gratitude", "admiration",
       "joy", "amusement", "excitement", "love", "optimism", "pride",
       "relief", "caring", "realization", "anger", "annoyance",
       "disgust", "disapproval"}
S_MAX = 0.18


EMOTIONS = (DATA / "emotions.txt").read_text().split()


def load(split):
    # TSV columns: text, comma-separated emotion INDICES into
    # emotions.txt, example id.
    rows = []
    for line in (DATA / f"{split}.tsv").read_text().splitlines():
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 3:
            continue
        text = parts[0]
        labels = {EMOTIONS[int(i)] for i in parts[1].split(",")}
        rows.append((text, labels))
    return rows


def label_of(labels):
    if labels & POS and not (labels & POS_AFFECT):
        return 1
    if labels and labels <= NEG:
        return 0
    return None


def xy(rows):
    X, y = [], []
    for text, labels in rows:
        v = label_of(labels)
        if v is not None:
            X.append(text)
            y.append(v)
    return X, np.array(y)


def clean(text):
    text = re.sub(r"http\S+|www\.\S+", " ", text)
    text = re.sub(r"\[NAME\]|\[RELIGION\]|\[GROUP\]", " ", text)
    return text.lower()


def ece(probs, y, bins=10):
    out, n = 0.0, len(y)
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        m = (probs >= lo) & (probs < hi if b < bins - 1 else probs <= hi)
        if m.sum():
            out += abs(probs[m].mean() - y[m].mean()) * m.sum() / n
    return round(float(out), 4)


def main():
    train_rows, dev_rows, test_rows = load("train"), load("dev"), load("test")
    Xtr, ytr = xy(train_rows)
    Xdv, ydv = xy(dev_rows)
    Xte, yte = xy(test_rows)
    neutral_dev = [t for t, lab in dev_rows if lab == {"neutral"}]
    print(f"kept: train {len(Xtr)} (pos {int(ytr.sum())}), "
          f"dev {len(Xdv)} (pos {int(ydv.sum())}), "
          f"test {len(Xte)} (pos {int(yte.sum())}), "
          f"dev neutral-only {len(neutral_dev)}")

    vec = TfidfVectorizer(preprocessor=clean, ngram_range=(1, 2),
                          min_df=3, max_features=25000, sublinear_tf=True)
    Ftr = vec.fit_transform(Xtr)
    Fdv, Fte = vec.transform(Xdv), vec.transform(Xte)

    best = None
    for C in (0.1, 0.3, 1.0, 3.0, 10.0):
        m = LogisticRegression(C=C, max_iter=1000, solver="lbfgs")
        m.fit(Ftr, ytr)
        ll = log_loss(ydv, m.predict_proba(Fdv)[:, 1])
        print(f"C={C}: dev log-loss {ll:.4f}")
        if best is None or ll < best[1]:
            best = (C, ll, m)
    C, _, model = best
    print(f"chosen C={C}")

    def raw_p(F):
        return model.predict_proba(F)[:, 1]

    def logit(p):
        p = np.clip(p, 1e-9, 1 - 1e-9)
        return np.log(p / (1 - p))

    z_dv = logit(raw_p(Fdv))
    res = minimize_scalar(
        lambda T: log_loss(ydv, 1 / (1 + np.exp(-z_dv / T))),
        bounds=(0.2, 5.0), method="bounded")
    T = float(res.x)
    print(f"temperature T={T:.3f} (dev NLL {res.fun:.4f} "
          f"vs raw {log_loss(ydv, raw_p(Fdv)):.4f})")

    def cal(F):
        return 1 / (1 + np.exp(-logit(raw_p(F)) / T))

    p_dv, p_te = cal(Fdv), cal(Fte)
    p_neutral = cal(vec.transform(neutral_dev))
    tau_0 = float(np.percentile(p_neutral, 95))
    tau_1 = 0.90
    for cand in np.arange(0.50, 0.99, 0.01):
        sel = p_dv >= cand
        if sel.sum() >= 30 and ydv[sel].mean() >= 0.85:
            tau_1 = float(cand)
            break
    print(f"tau_0={tau_0:.3f} (dev neutral p95), tau_1={tau_1:.3f}")
    # Single-turn L1 cut: dev F1-optimal threshold (round-2 decoupling).
    best_f1, tier_l1_cut = 0.0, 0.40
    for cand in np.arange(0.05, 0.95, 0.01):
        pred = p_dv >= cand
        tp = float((pred & (ydv == 1)).sum())
        fp = float((pred & (ydv == 0)).sum())
        fn = float(((~pred) & (ydv == 1)).sum())
        f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
        if f1 > best_f1:
            best_f1, tier_l1_cut = f1, float(cand)
    print(f"tier_l1_cut={tier_l1_cut:.2f} (dev F1 {best_f1:.3f})")

    metrics = {
        "corpus": "GoEmotions (Demszky et al. 2020), official splits",
        "label_mapping": "y=1: sadness/grief/fear/nervousness/remorse "
                         "without positive-affect conflict; y=0: labels "
                         "within neutral/positive/externalizing set; "
                         "ambiguous rows dropped",
        "kept": {"train": len(Xtr), "train_pos": int(ytr.sum()),
                 "dev": len(Xdv), "dev_pos": int(ydv.sum()),
                 "test": len(Xte), "test_pos": int(yte.sum()),
                 "dev_neutral_only": len(neutral_dev)},
        "C": C, "temperature": round(T, 4),
        "tau_0": round(tau_0, 4), "tau_1": round(tau_1, 4),
        "tier_l1_cut": round(tier_l1_cut, 4),
        "dev_f1_at_l1_cut": round(best_f1, 4),
        "s_max": S_MAX,
        "dev": {"auroc": round(float(roc_auc_score(ydv, p_dv)), 4),
                "pr_auc": round(float(average_precision_score(ydv, p_dv)), 4),
                "log_loss_cal": round(float(log_loss(ydv, p_dv)), 4),
                "ece_cal": ece(p_dv, ydv)},
        "test": {"auroc": round(float(roc_auc_score(yte, p_te)), 4),
                 "pr_auc": round(float(average_precision_score(yte, p_te)), 4),
                 "log_loss_cal": round(float(log_loss(yte, p_te)), 4),
                 "ece_cal": ece(p_te, yte)},
    }
    vocab = vec.get_feature_names_out()
    weights = {
        "format": "safetriage-distress-v1",
        "vocab": {tok: i for i, tok in enumerate(vocab)},
        "idf": [round(float(v), 6) for v in vec.idf_],
        "coef": [round(float(v), 6) for v in model.coef_[0]],
        "intercept": float(model.intercept_[0]),
        "temperature": round(T, 4),
        "tau_0": round(tau_0, 4), "tau_1": round(tau_1, 4),
        "tier_l1_cut": round(tier_l1_cut, 4),
        "s_max": S_MAX,
        "training": metrics,
    }
    out = ROOT / "src" / "distress_model.json"
    out.write_text(json.dumps(weights))
    (ROOT / "artifacts" / "distress_training.json").write_text(
        json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))
    print(f"model -> {out} ({out.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    sys.exit(main())
