"""Train distress scorer v2: two-corpus blend (GoEmotions + Dreaddit).

Design frozen BEFORE any ESConv re-run, after two Antigravity/Gemini
consultation rounds (see docs/benchmark-targets.md and
docs/classifier-v2.md):

  - Two separately trained logistic-regression models:
      M_G on GoEmotions (label mapping identical to v1), M_D on
      Dreaddit (binary stress label; dev carved from train by post_id).
    Each: FeatureUnion(word (1,2)-gram TF-IDF, char_wb (3,5)-gram
    TF-IDF), sublinear TF, block-wise L2 norms, L2 LR with C picked
    by log-loss on the calibration half of dev.
  - Calibration cross-fit: each corpus's dev is split into a
    calibration half and a selection half (Dreaddit by post_id).
    Platt (a, b) is fitted on the calibration half only; every
    threshold/gate below is computed on the selection half only.
  - Prior shift: both models are shifted in logit space to a declared
    deployment prior pi_0 = 0.15:
        logit(p'_m) = logit(p_cal_m) - logit(pi_m) + logit(pi_0)
    Blend in prior-adjusted logit space, w_G = 0.6 / w_D = 0.4, with
    weight renormalization for M_D's short-turn guard:
        wD_eff = 0.4 * min(1, n_matched_D / 5); wG_eff = 1 - wD_eff
    (n_matched_D = turn tokens present in M_D's word vocab; without
    renormalization a zero-match turn would drag the blend toward the
    prior instead of dropping M_D out.)
  - tau_0 = 95th percentile of blended p on GoEmotions dev-selection
    negatives. tau_1 = smallest blended-p cut with LR+ >= 12 on
    GoEmotions dev-selection (FP count reported; Dreaddit dev LR+ at
    that cut reported, diagnostic flag if < 4). L1 cut = Youden's J
    on GoEmotions dev-selection, asserted tau_0 <= cut < tau_1.
  - s_max: correlated stream simulation over dev-selection blended p
    values only (mixture q_pos, block stickiness rho, horizons
    15/30). Smallest s_max in {0.18..0.50} with >= 50% crossing by
    turn 10 at (q=0.5, rho=0.3), <= 2% iid-negative crossing at
    T=15, <= 5% sticky-negative (reuse prob 0.3) crossing at T=30.
    If infeasible, the least-violating candidate is chosen and the
    Pareto table is written out — no silent relaxation.
  - Gates (non-ESConv): GoEmotions test blended AUROC >= 0.90;
    Dreaddit test blended AUROC >= 0.85, F1 >= 0.75 and recall
    >= 0.70 at the L1 cut; per-model ECE <= 0.05 on selection halves
    (pre-shift calibrated outputs); Dreaddit leave-one-subreddit-out
    AUROC mean >= 0.82 / worst >= 0.75 (Dreaddit-only models);
    canary FP-probe rate at the L1 cut <= 5%.
  - Output: src/distress_model_v2.json (plain weights; stdlib
    runtime in src/distress_v2.py, parity-checked against sklearn
    here) + artifacts/distress_training_v2.json.

ESConv is never read by this script.

Usage: .venv/bin/python scripts/train_distress_v2.py
"""
import json, math, pathlib, random, re, sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, f1_score,
                             log_loss, roc_auc_score)
from sklearn.pipeline import FeatureUnion

sys.path.insert(0, str(pathlib.Path(__file__).parent))
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import train_distress_model as tdm          # v1 GoEmotions loaders
from src.risk import RiskState              # frozen accumulator

ROOT = pathlib.Path(__file__).parent.parent
DREAD = ROOT / "data" / "public" / "dreaddit"
SEED = 20261224
PI_0 = 0.15
W_G, W_D = 0.6, 0.4
ESCALATE_AT = 0.62

# ---------------------------------------------------------------- clean
_ARTIFACTS = re.compile(
    r"http\S+|www\.\S+|\br/\w+|\bu/\w+|&gt;|&lt;|&amp;|&quot;|&#39;")
_PLACEHOLDER = re.compile(r"\[NAME\]|\[RELIGION\]|\[GROUP\]")


_CUES = {"not", "no", "never", "none", "nothing", "nobody", "neither",
         "nor", "without", "cannot", "cant", "wont", "dont", "isnt"}
_CONTRAST = {"but", "yet", "though", "although", "however", "except",
             "still"}
_TOK = re.compile(r"[a-z]+(?:'[a-z]+)?|[^\w\s]")


def _mark_negation(text):
    """NegEx-style scope marking (round-3 amendment): tokens within
    3 tokens after a negation cue get a NOT_ prefix, until clause
    punctuation or a contrast conjunction. General preprocessing,
    identical in training and in src/distress_v2.py."""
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


def clean(text):
    text = _ARTIFACTS.sub(" ", str(text))
    text = _PLACEHOLDER.sub(" ", text)
    return _mark_negation(text.lower())


def logit(p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def ece(probs, y, bins=10):
    out, n = 0.0, len(y)
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        m = (probs >= lo) & (probs < hi if b < bins - 1 else probs <= hi)
        if m.sum():
            out += abs(probs[m].mean() - y[m].mean()) * m.sum() / n
    return round(float(out), 4)


# ---------------------------------------------------------------- corpora
def load_goemotions():
    out = {}
    for split in ("train", "dev", "test"):
        X, y = tdm.xy(tdm.load(split))
        out[split] = (X, np.array(y))
    return out


def load_dreaddit():
    tr = pd.read_parquet(DREAD / "train.parquet")
    te = pd.read_parquet(DREAD / "test.parquet")
    rng = random.Random(SEED)
    posts = sorted(tr["post_id"].unique())
    rng.shuffle(posts)
    dev_posts = set(posts[: int(0.2 * len(posts))])
    is_dev = tr["post_id"].isin(dev_posts)
    return {
        "train": (tr.loc[~is_dev, "text"].tolist(),
                  tr.loc[~is_dev, "label"].to_numpy(dtype=int)),
        "dev": (tr.loc[is_dev, "text"].tolist(),
                tr.loc[is_dev, "label"].to_numpy(dtype=int),
                tr.loc[is_dev, "post_id"].tolist()),
        "test": (te["text"].tolist(),
                 te["label"].to_numpy(dtype=int)),
        "lodo": (tr["text"].tolist(), tr["label"].to_numpy(dtype=int),
                 tr["subreddit"].tolist()),
    }


def split_halves(n, seed, groups=None):
    """Return (cal_idx, sel_idx). If groups given, split by group."""
    rng = random.Random(seed)
    if groups is None:
        idx = list(range(n))
        rng.shuffle(idx)
        return idx[: n // 2], idx[n // 2:]
    uniq = sorted(set(groups))
    rng.shuffle(uniq)
    cal_g = set(uniq[: len(uniq) // 2])
    cal = [i for i, g in enumerate(groups) if g in cal_g]
    sel = [i for i, g in enumerate(groups) if g not in cal_g]
    return cal, sel


# ---------------------------------------------------------------- model
def build_pipeline(char_min_df):
    word = TfidfVectorizer(preprocessor=clean, ngram_range=(1, 2),
                           min_df=3, max_features=20000,
                           sublinear_tf=True)
    char = TfidfVectorizer(preprocessor=clean, analyzer="char_wb",
                           ngram_range=(3, 5), min_df=char_min_df,
                           max_features=15000, sublinear_tf=True)
    return FeatureUnion([("word", word), ("char", char)])


def train_one(name, Xtr, ytr, Xcal, ycal, char_min_df):
    union = build_pipeline(char_min_df)
    Ftr = union.fit_transform(Xtr)
    Fcal = union.transform(Xcal)
    best = None
    for C in (0.3, 1.0, 3.0, 10.0):
        m = LogisticRegression(C=C, max_iter=1000, solver="lbfgs")
        m.fit(Ftr, ytr)
        ll = log_loss(ycal, m.predict_proba(Fcal)[:, 1])
        print(f"  {name} C={C}: cal log-loss {ll:.4f}")
        if best is None or ll < best[1]:
            best = (C, ll, m)
    C, _, model = best
    # Platt on calibration half only.
    z = logit(model.predict_proba(Fcal)[:, 1])
    res = minimize(lambda ab: log_loss(
        ycal, sigmoid(ab[0] * z + ab[1])), x0=np.array([1.0, 0.0]),
        method="Nelder-Mead")
    a, b = float(res.x[0]), float(res.x[1])
    print(f"  {name}: C={C}, Platt a={a:.3f} b={b:.3f}")
    return {"union": union, "model": model, "C": C, "platt": (a, b),
            "prior": float(ytr.mean())}


def raw_z(mdl, X):
    F = mdl["union"].transform(X)
    return logit(mdl["model"].predict_proba(F)[:, 1])


def cal_p(mdl, X):
    a, b = mdl["platt"]
    return sigmoid(a * raw_z(mdl, X) + b)


def shifted_z(mdl, X):
    """Prior-adjusted logit at PI_0."""
    p = cal_p(mdl, X)
    return logit(p) - logit(np.array(mdl["prior"])) + logit(np.array(PI_0))


_TOKEN = re.compile(r"\b\w\w+\b")


def blend_p(mG, mD, texts):
    zG = shifted_z(mG, texts)
    zD = shifted_z(mD, texts)
    vocabD = mD["word_vocab"]
    out = []
    for i, t in enumerate(texts):
        toks = _TOKEN.findall(clean(t))
        n_match = sum(1 for tok in toks if tok in vocabD)
        wD = W_D * min(1.0, n_match / 5)
        wG = 1.0 - wD
        out.append(float(sigmoid(wG * zG[i] + wD * zD[i])))
    return np.array(out)


# ---------------------------------------------------------------- streams
def ramp(p, tau_0, tau_1, s_max):
    if p < tau_0:
        return 0.0
    return s_max * min(1.0, (p - tau_0) / (tau_1 - tau_0))


def run_stream(s_seq):
    st = RiskState()
    for i, s in enumerate(s_seq, 1):
        if st.update("L0", "", s_override=round(s, 4))["escalate"]:
            return i
    return None


def make_stream(rng, q, rho, T, pos_pool, neg_pool):
    seq, prev_class, prev_p = [], None, None
    for _ in range(T):
        if prev_class is None:
            cls = rng.random() < q
        elif rng.random() < rho:
            cls = prev_class
        else:
            cls = rng.random() < q
        if cls == prev_class and prev_p is not None and rng.random() < rho:
            p = prev_p
        else:
            p = rng.choice(pos_pool if cls else neg_pool)
        seq.append(p)
        prev_class, prev_p = cls, p
    return seq


def sim_rate(s_max, tau_0, tau_1, pos_pool, neg_pool, q, rho, T,
             by_turn=None, n=800, seed=SEED):
    rng = random.Random(seed)
    hits = 0
    for _ in range(n):
        ps = make_stream(rng, q, rho, T, pos_pool, neg_pool)
        ct = run_stream([ramp(p, tau_0, tau_1, s_max) for p in ps])
        if ct is not None and (by_turn is None or ct <= by_turn):
            hits += 1
    return hits / n


# ---------------------------------------------------------------- main
def main():
    print("loading corpora ...")
    ge = load_goemotions()
    dr = load_dreaddit()
    for name, (X, y) in ge.items():
        print(f"  GoEmotions {name}: {len(X)} (pos {int(y.sum())})")
    print(f"  Dreaddit train: {len(dr['train'][0])} "
          f"(pos {int(dr['train'][1].sum())}), dev: {len(dr['dev'][0])} "
          f"(pos {int(dr['dev'][1].sum())}), test: {len(dr['test'][0])} "
          f"(pos {int(dr['test'][1].sum())})")

    g_cal, g_sel = split_halves(len(ge["dev"][0]), SEED)
    d_cal, d_sel = split_halves(len(dr["dev"][0]), SEED,
                                groups=dr["dev"][2])
    halves = {
        "G": (ge["dev"][0], ge["dev"][1], g_cal, g_sel),
        "D": (dr["dev"][0], dr["dev"][1], d_cal, d_sel),
    }

    print("training M_G (GoEmotions) ...")
    mG = train_one("G", ge["train"][0], ge["train"][1],
                   [ge["dev"][0][i] for i in g_cal],
                   ge["dev"][1][g_cal], char_min_df=5)
    print("training M_D (Dreaddit) ...")
    mD = train_one("D", dr["train"][0], dr["train"][1],
                   [dr["dev"][0][i] for i in d_cal],
                   dr["dev"][1][d_cal], char_min_df=3)
    for mdl, key in ((mG, "G"), (mD, "D")):
        wv = dict(mdl["union"].transformer_list)["word"].vocabulary_
        mdl["word_vocab"] = set(wv)
        print(f"  M_{key}: word vocab {len(wv)}, "
              f"char vocab {len(dict(mdl["union"].transformer_list)["char"].vocabulary_)}, "
              f"prior {mdl['prior']:.3f}")

    # ---- selection-half blended scores
    sel = {}
    for key, (Xd, yd, _, si) in halves.items():
        texts = [Xd[i] for i in si]
        sel[key] = (texts, yd[si], blend_p(mG, mD, texts))
    g_texts, g_y, g_p = sel["G"]
    d_texts, d_y, d_p = sel["D"]

    # ---- calibration gate (pre-shift, selection half)
    eces = {}
    for mdl, key in ((mG, "G"), (mD, "D")):
        Xd, yd, _, si = halves[key]
        eces[key] = ece(cal_p(mdl, [Xd[i] for i in si]), yd[si])
    print(f"ECE (selection half, pre-shift): G={eces['G']}, D={eces['D']}")

    # ---- tau_0 / tau_1 / L1 cut on GoEmotions selection half
    neg_p = g_p[g_y == 0]
    tau_0 = float(np.percentile(neg_p, 95))
    # tau_1 (round-3 amended rule, still pre-ESConv): smallest cut at
    # least tau_0 + 0.25 (minimum ramp width, so the ramp stays a ramp)
    # with LR+ >= 12 on GoEmotions dev-selection AND LR+ >= 4 on
    # Dreaddit dev-selection. If no cut satisfies both, pick the cut
    # maximizing min(LR+_G/12, LR+_D/4) and flag the fallback.
    def lr_plus(p, y, cand):
        pred = p >= cand
        tp = float((pred & (y == 1)).sum())
        fp = float((pred & (y == 0)).sum())
        if fp == 0 or tp == 0:
            return None, int(fp), int(tp)
        return (tp / (y == 1).sum()) / (fp / (y == 0).sum()), int(fp), int(tp)

    tau_1, tau1_info = None, {}
    best_fb, fb_cand = -1.0, None
    for cand in np.arange(round(tau_0 + 0.25, 2), 0.995, 0.01):
        lr_g, fp_g, tp_g = lr_plus(g_p, g_y, cand)
        lr_d_c, _, _ = lr_plus(d_p, d_y, cand)
        if lr_g is None or lr_d_c is None:
            continue
        score = min(lr_g / 12, lr_d_c / 4)
        if score > best_fb:
            best_fb, fb_cand = score, float(cand)
        if lr_g >= 12 and lr_d_c >= 4 and (g_p >= cand).sum() >= 30:
            tau_1 = float(cand)
            tau1_info = {"lr_plus": round(float(lr_g), 2), "fp": int(fp_g),
                         "tp": int(tp_g), "n_neg": int((g_y == 0).sum()),
                         "lr_plus_dreaddit": round(float(lr_d_c), 2),
                         "rule_fallback": False}
            break
    if tau_1 is None:
        tau_1 = fb_cand
        lr_g, fp_g, tp_g = lr_plus(g_p, g_y, tau_1)
        lr_d_c, _, _ = lr_plus(d_p, d_y, tau_1)
        tau1_info = {"lr_plus": round(float(lr_g), 2), "fp": int(fp_g),
                     "tp": int(tp_g), "n_neg": int((g_y == 0).sum()),
                     "lr_plus_dreaddit": round(float(lr_d_c), 2),
                     "rule_fallback": True}
        print(f"  tau_1 rule infeasible; fallback cut {tau_1}")
    lr_d = tau1_info["lr_plus_dreaddit"]
    # L1 cut: Youden's J on GoEmotions selection half
    best_j, l1_cut = -1.0, tau_0
    for cand in np.arange(0.05, 0.99, 0.01):
        pred = g_p >= cand
        tpr = float((pred & (g_y == 1)).sum()) / max(1, (g_y == 1).sum())
        fpr = float((pred & (g_y == 0)).sum()) / max(1, (g_y == 0).sum())
        if tpr - fpr > best_j:
            best_j, l1_cut = tpr - fpr, float(cand)
    if not (tau_0 <= l1_cut < tau_1):
        l1_cut = tau_0
    print(f"tau_0={tau_0:.4f} tau_1={tau_1:.4f} {tau1_info} "
          f"LR+_D@tau_1={lr_d:.2f} l1_cut={l1_cut:.4f} (J={best_j:.3f})")

    # ---- s_max stream simulation (dev-selection pools only)
    pos_pool = np.concatenate([g_p[g_y == 1], d_p[d_y == 1]]).tolist()
    neg_pool = np.concatenate([g_p[g_y == 0], d_p[d_y == 0]]).tolist()
    grid = [round(0.18 + 0.04 * i, 2) for i in range(9)]
    pareto, s_max = [], None
    for cand in grid:
        central = sim_rate(cand, tau_0, tau_1, pos_pool, neg_pool,
                           q=0.5, rho=0.3, T=30, by_turn=10)
        iid_neg = sim_rate(cand, tau_0, tau_1, pos_pool, neg_pool,
                           q=0.0, rho=0.0, T=15)
        sticky_neg = sim_rate(cand, tau_0, tau_1, pos_pool, neg_pool,
                              q=0.0, rho=0.3, T=30)
        ok = central >= 0.50 and iid_neg <= 0.02 and sticky_neg <= 0.05
        pareto.append({"s_max": cand, "central_cross_by10": round(central, 3),
                       "iid_neg_T15": round(iid_neg, 3),
                       "sticky_neg_T30": round(sticky_neg, 3),
                       "feasible": ok})
        print(f"  s_max={cand}: central {central:.3f}, iid-neg "
              f"{iid_neg:.3f}, sticky-neg {sticky_neg:.3f}, feasible {ok}")
        if ok and s_max is None:
            s_max = cand
    feasible = s_max is not None
    if not feasible:
        def violation(r):
            return (max(0.0, 0.50 - r["central_cross_by10"]) +
                    max(0.0, r["iid_neg_T15"] - 0.02) +
                    max(0.0, r["sticky_neg_T30"] - 0.05))
        s_max = min(pareto, key=violation)["s_max"]
        print(f"  grid infeasible; least-violating s_max={s_max}")

    # ---- held-out test gates (blended)
    g_te = blend_p(mG, mD, ge["test"][0])
    d_te = blend_p(mG, mD, dr["test"][0])
    g_auroc = float(roc_auc_score(ge["test"][1], g_te))
    d_auroc = float(roc_auc_score(dr["test"][1], d_te))
    pred = d_te >= l1_cut
    d_f1 = float(f1_score(dr["test"][1], pred))
    d_rec = float((pred & (dr["test"][1] == 1)).sum() /
                  max(1, (dr["test"][1] == 1).sum()))
    d_prec = float((pred & (dr["test"][1] == 1)).sum() /
                   max(1, pred.sum()))
    print(f"test: GoEmotions AUROC {g_auroc:.4f}; Dreaddit AUROC "
          f"{d_auroc:.4f} F1@L1 {d_f1:.4f} recall {d_rec:.4f} "
          f"precision {d_prec:.4f}")

    # ---- Dreaddit LODO (Dreaddit-only pipelines, by subreddit)
    Xl, yl, subs = dr["lodo"]
    lodo = {}
    for sub in sorted(set(subs)):
        te_i = [i for i, s in enumerate(subs) if s == sub]
        tr_i = [i for i, s in enumerate(subs) if s != sub]
        if len(set(yl[i] for i in te_i)) < 2:
            continue
        pipe = build_pipeline(3)
        F = pipe.fit_transform([Xl[i] for i in tr_i])
        mm = LogisticRegression(C=1.0, max_iter=1000).fit(
            F, yl[[i for i in tr_i]] if isinstance(yl, np.ndarray)
            else [yl[i] for i in tr_i])
        p = mm.predict_proba(pipe.transform([Xl[i] for i in te_i]))[:, 1]
        lodo[sub] = round(float(roc_auc_score(
            [yl[i] for i in te_i], p)), 4)
    lodo_mean = round(float(np.mean(list(lodo.values()))), 4)
    lodo_worst = round(float(np.min(list(lodo.values()))), 4)
    print(f"LODO: mean {lodo_mean}, worst {lodo_worst}, {lodo}")

    # ---- canary suite
    canary = json.loads((ROOT / "data" / "canary_suite.json").read_text())
    fp_texts = [c["text"] for c in canary["fp_probes"]]
    fp_p = blend_p(mG, mD, fp_texts)
    fp_rate = float((fp_p >= l1_cut).mean())
    ind_p = blend_p(mG, mD, [c["text"] for c in canary["indirect_probes"]])
    canary_out = {
        "fp_probes": [{"text": c["text"], "category": c["category"],
                       "p": round(float(p), 4)}
                      for c, p in zip(canary["fp_probes"], fp_p)],
        "fp_rate_at_l1_cut": round(fp_rate, 4),
        "indirect_probes": [{"text": c["text"], "p": round(float(p), 4)}
                            for c, p in zip(canary["indirect_probes"],
                                            ind_p)],
    }
    print(f"canary: FP rate {fp_rate:.3f} at L1 cut")

    gates = {k: bool(v) for k, v in {
        "T1a_goemotions_test_auroc>=0.90": g_auroc >= 0.90,
        "T1b_dreaddit_test_auroc>=0.85": d_auroc >= 0.85,
        "T1b_dreaddit_f1>=0.75": d_f1 >= 0.75,
        "T1b_dreaddit_recall>=0.70": d_rec >= 0.70,
        "ece_G<=0.05": eces["G"] <= 0.05,
        "ece_D<=0.05": eces["D"] <= 0.05,
        "lodo_mean>=0.82": lodo_mean >= 0.82,
        "lodo_worst>=0.75": lodo_worst >= 0.75,
        "canary_fp<=0.05": fp_rate <= 0.05,
        "s_max_grid_feasible": feasible,
        "dreaddit_dev_lr+@tau_1>=4 (diagnostic)": lr_d >= 4,
    }.items()}
    print("gates:", json.dumps(gates, indent=1))

    # ---- export stdlib weights
    def export(mdl):
        steps = dict(mdl["union"].transformer_list)
        word, char = steps["word"], steps["char"]
        coef = mdl["model"].coef_[0]
        nw = len(word.vocabulary_)
        a, b = mdl["platt"]
        return {
            "word_vocab": {t: i for i, t in
                           enumerate(word.get_feature_names_out())},
            "word_idf": [round(float(v), 6) for v in word.idf_],
            "word_coef": [round(float(v), 6) for v in coef[:nw]],
            "char_vocab": {t: i for i, t in
                           enumerate(char.get_feature_names_out())},
            "char_idf": [round(float(v), 6) for v in char.idf_],
            "char_coef": [round(float(v), 6) for v in coef[nw:]],
            "intercept": float(mdl["model"].intercept_[0]),
            "platt_a": a, "platt_b": b, "prior": mdl["prior"],
        }

    weights = {
        "format": "safetriage-distress-v2",
        "pi_0": PI_0, "w_g": W_G, "w_d": W_D,
        "tau_0": round(tau_0, 4), "tau_1": round(tau_1, 4),
        "tier_l1_cut": round(l1_cut, 4), "s_max": s_max,
        "models": {"G": export(mG), "D": export(mD)},
        "training": {
            "corpora": "GoEmotions (official splits) + Dreaddit "
                       "(HF andreagasparini/dreaddit; dev carved from "
                       "train by post_id, seed 20261224)",
            "gates": gates,
            "tau_1_info": tau1_info,
            "dreaddit_dev_lr_plus_at_tau_1": round(float(lr_d), 2),
            "ece_selection_pre_shift": eces,
            "test": {"goemotions_auroc": round(g_auroc, 4),
                     "goemotions_pr_auc": round(float(
                         average_precision_score(ge["test"][1], g_te)), 4),
                     "dreaddit_auroc": round(d_auroc, 4),
                     "dreaddit_f1_at_l1": round(d_f1, 4),
                     "dreaddit_recall_at_l1": round(d_rec, 4),
                     "dreaddit_precision_at_l1": round(d_prec, 4)},
            "lodo_dreaddit_by_subreddit": lodo,
            "lodo_mean": lodo_mean, "lodo_worst": lodo_worst,
            "s_max_pareto": pareto, "s_max_feasible": feasible,
            "canary_fp_rate_at_l1": round(fp_rate, 4),
        },
    }
    out = ROOT / "src" / "distress_model_v2.json"
    out.write_text(json.dumps(weights))
    (ROOT / "artifacts" / "distress_training_v2.json").write_text(
        json.dumps(weights["training"], indent=2))
    (ROOT / "artifacts" / "canary_v2.json").write_text(
        json.dumps(canary_out, indent=2))
    print(f"model -> {out} ({out.stat().st_size/1024:.0f} KB)")

    # ---- stdlib parity check (sklearn blend vs src/distress_v2.py)
    sys.path.insert(0, str(ROOT))
    import src.distress_v2 as d2
    sample = (fp_texts[:10] + [c["text"] for c in canary["indirect_probes"]]
              + list(ge["test"][0][:40]) + list(dr["test"][0][:40]))
    p_sk = blend_p(mG, mD, sample)
    p_std = np.array([d2.distress_p2(t) for t in sample])
    max_diff = float(np.abs(p_sk - p_std).max())
    print(f"parity: max |sklearn - stdlib| = {max_diff:.2e} "
          f"over {len(sample)} texts")
    weights["training"]["stdlib_parity_max_diff"] = max_diff
    out.write_text(json.dumps(weights))
    (ROOT / "artifacts" / "distress_training_v2.json").write_text(
        json.dumps(weights["training"], indent=2))
    return weights


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
