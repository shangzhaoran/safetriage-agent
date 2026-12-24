"""SafeTriage classifier v5 - frozen run (Kaggle kernel).

Implements docs/classifier-v5-plan.md exactly (pre-registered and
frozen 2026-12-24 before any v5 inference; canary v2 SHA-256
dc5a0e32cc52f0c49888d7cdfb112e99e6e32fa9493f7627baa6d1a0c13230cc):

  - Arm A: v4 seed-303 checkpoints (dataset ckpt_A_G / ckpt_A_D),
    re-scored through the identical v4 pipeline. Baseline only,
    not promotable.
  - Arm B: decomposed NLI verifier (MoritzLaurer DeBERTa-v3-base
    mnli-fever-anli, FP32) with three frozen atomic hypotheses
    H_auth / H_now / H_deny; parameters selected on the Dreaddit
    selection half only under the non-degeneracy guard.
  - Arm C: CFDA counterfactual augmentation (negation /
    past-resolved / third-person flips 1->0 with matched 1->1
    controls), weighted CE (hard negatives x2) + lambda pair
    margin loss; lambda in {0.25, 1.0} selected on CFDA-dev +
    selection halves only. Matched seed 303, v4 recipe otherwise.
  - Arm C+B: Arm C checkpoints + Arm B's frozen verifier.
  - Blend locked 0.6/0.4, prior shift pi_0 = 0.15, Platt on
    calibration halves, v2/v4 threshold rules on selection halves.
  - Readout order: selection freeze -> test gates -> canary v2
    aggregates (per-item canary scores are NEVER saved or printed)
    -> promotion C -> B -> C+B -> ESConv last, promoted arm only.
  - FP32 everywhere (v4 round-12 load_clf enforcement), M_D batch
    16, expandable_segments, atomic events/JSON writes, smoke test.
ESConv is NOT touched until the gate section at the bottom.
"""
import glob, json, math, os, random, re, sys, time

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF",
                      "expandable_segments:True")

import numpy as np

T0 = time.time()
WORK = "/kaggle/working"
os.makedirs(WORK, exist_ok=True)
EVENTS = os.path.join(WORK, "events.jsonl")
SOFT_DEADLINE = 12600  # 3.5 h


def log(msg):
    line = f"[{time.time() - T0:8.1f}s] {msg}"
    print(line, flush=True)
    with open(EVENTS, "a") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def save_json(name, obj):
    tmp = os.path.join(WORK, name + ".tmp")
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, os.path.join(WORK, name))


def time_left():
    return SOFT_DEADLINE - (time.time() - T0)


# ---------------------------------------------------------------- data
DATA = None
for hit in glob.glob("/kaggle/input/**/canary_suite_v2.json",
                     recursive=True):
    DATA = os.path.dirname(hit)
    break
if not DATA:
    seen = []
    for root, dirs, files in os.walk("/kaggle/input"):
        depth = root.count(os.sep)
        if depth <= 6:
            seen.append(root + " :: " + ",".join(sorted(files)[:8]))
        if len(seen) > 60:
            break
    print("INPUT TREE:\n" + "\n".join(seen), flush=True)
assert DATA, "dataset not found"
log(f"data dir: {DATA}")

SPLIT_SEED = 20261224
SEED = 303
PI_0 = 0.15
W_G, W_D = 0.6, 0.4
BACKBONE = "microsoft/deberta-v3-base"
NLI_MODEL = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"
H_AUTH = "The author is describing their own feelings or experiences."
H_NOW = ("The feelings or experiences described are happening now "
         "or are still ongoing.")
H_DENY = ("The author explicitly says that they do not currently "
          "have the feelings or experiences described.")
HYPOTHESES = [H_AUTH, H_NOW, H_DENY]

POS = {"sadness", "grief", "fear", "nervousness", "remorse"}
POS_AFFECT = {"joy", "amusement", "excitement", "gratitude", "love",
              "pride", "relief"}
NEG = {"neutral", "approval", "curiosity", "gratitude", "admiration",
       "joy", "amusement", "excitement", "love", "optimism", "pride",
       "relief", "caring", "realization", "anger", "annoyance",
       "disgust", "disapproval"}

EMOTIONS = open(os.path.join(DATA, "goemotions", "emotions.txt")).read().split()


def ge_load(split):
    rows = []
    path = os.path.join(DATA, "goemotions", f"{split}.tsv")
    for line in open(path).read().splitlines():
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 3:
            continue
        labels = {EMOTIONS[int(i)] for i in parts[1].split(",")}
        rows.append((parts[0], labels))
    X, y = [], []
    for text, labels in rows:
        if labels & POS and not (labels & POS_AFFECT):
            v = 1
        elif labels and labels <= NEG:
            v = 0
        else:
            continue
        X.append(text)
        y.append(v)
    return X, np.array(y)


def split_halves(n, seed, groups=None):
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


def load_all():
    import pandas as pd
    ge = {s: ge_load(s) for s in ("train", "dev", "test")}
    tr = pd.read_parquet(os.path.join(DATA, "dreaddit", "train.parquet"))
    te = pd.read_parquet(os.path.join(DATA, "dreaddit", "test.parquet"))
    rng = random.Random(SPLIT_SEED)
    posts = sorted(tr["post_id"].unique())
    rng.shuffle(posts)
    dev_posts = set(posts[: int(0.2 * len(posts))])
    is_dev = tr["post_id"].isin(dev_posts)
    dr = {
        "train": (tr.loc[~is_dev, "text"].tolist(),
                  tr.loc[~is_dev, "label"].to_numpy(dtype=int)),
        "dev": (tr.loc[is_dev, "text"].tolist(),
                tr.loc[is_dev, "label"].to_numpy(dtype=int),
                tr.loc[is_dev, "post_id"].tolist()),
        "test": (te["text"].tolist(),
                 te["label"].to_numpy(dtype=int)),
    }
    return ge, dr


GE, DR = load_all()
G_CAL, G_SEL = split_halves(len(GE["dev"][0]), SPLIT_SEED)
D_CAL, D_SEL = split_halves(len(DR["dev"][0]), SPLIT_SEED,
                            groups=DR["dev"][2])
CANARY2 = json.load(open(os.path.join(DATA, "canary_suite_v2.json")))
FP2 = CANARY2["fp_probes"]
TP2 = CANARY2["tp_controls"]
IND2 = CANARY2["indirect_probes"]
assert len(FP2) == 60 and len(TP2) == 20 and len(IND2) == 10
log(f"GoEmotions train {len(GE['train'][0])} dev {len(GE['dev'][0])} "
    f"test {len(GE['test'][0])}; Dreaddit train {len(DR['train'][0])} "
    f"dev {len(DR['dev'][0])} test {len(DR['test'][0])}; "
    f"canary v2 fp {len(FP2)} tp {len(TP2)} ind {len(IND2)}")

# ---------------------------------------------------------------- math
def logit(p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def auroc(y, p):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p))


def platt_fit(z, y):
    from scipy.optimize import minimize
    from sklearn.metrics import log_loss
    res = minimize(lambda ab: log_loss(y, sigmoid(ab[0] * z + ab[1])),
                   x0=np.array([1.0, 0.0]), method="Nelder-Mead")
    return float(res.x[0]), float(res.x[1])


# ---------------------------------------------------------------- torch
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset
from transformers import (AutoModelForSequenceClassification,
                          AutoTokenizer, get_linear_schedule_with_warmup)

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
log(f"torch {torch.__version__}, device {DEVICE}, "
    f"gpus {torch.cuda.device_count()}")
TOK = AutoTokenizer.from_pretrained(BACKBONE)


def load_clf(source=None):
    """Load a classifier ENFORCING FP32 (v4 round-12 fix)."""
    src = source if source is not None else BACKBONE
    try:
        m = AutoModelForSequenceClassification.from_pretrained(
            src, num_labels=2, dtype=torch.float32)
    except TypeError:
        m = AutoModelForSequenceClassification.from_pretrained(
            src, num_labels=2, torch_dtype=torch.float32)
    return m.float()


def clean_enc(text):
    text = re.sub(r"http\S+|www\.\S+", " ", str(text))
    text = re.sub(r"\[NAME\]|\[RELIGION\]|\[GROUP\]", " ", text)
    return text


class TextDS(Dataset):
    def __init__(self, texts, labels=None):
        self.texts = [clean_enc(t) for t in texts]
        self.labels = labels

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, i):
        return self.texts[i], (None if self.labels is None
                               else int(self.labels[i]))


def collate(batch, max_len):
    texts = [b[0] for b in batch]
    enc = TOK(texts, truncation=True, max_length=max_len,
              padding=True, return_tensors="pt")
    labels = [b[1] for b in batch]
    if labels[0] is not None:
        enc["labels"] = torch.tensor(labels)
    return enc


@torch.no_grad()
def predict_probs(model, texts, max_len, batch=64):
    model.eval()
    ds = TextDS(texts)
    dl = DataLoader(ds, batch_size=batch, shuffle=False,
                    collate_fn=lambda b: collate(b, max_len))
    out = []
    for enc in dl:
        enc = {k: v.to(DEVICE) for k, v in enc.items()}
        logits = model(**enc).logits
        out.append(torch.softmax(logits, -1)[:, 1].float().cpu().numpy())
    return np.concatenate(out)


def param_groups(model):
    decay, no_decay = [], []
    for n, p in model.named_parameters():
        if not p.requires_grad:
            continue
        hi = ("classifier" in n) or ("pooler" in n)
        if n.endswith("bias") or "LayerNorm" in n or "layer_norm" in n:
            no_decay.append({"params": [p], "weight_decay": 0.0,
                             "lr": 1e-4 if hi else 2e-5})
        else:
            decay.append({"params": [p], "weight_decay": 0.01,
                          "lr": 1e-4 if hi else 2e-5})
    return decay + no_decay


def smoke_test():
    log(f"smoke test: 60 steps {BACKBONE} FP32 ...")
    torch.manual_seed(0)
    model = load_clf().to(DEVICE)
    non_fp32 = [n for n, p in model.named_parameters()
                if p.dtype != torch.float32]
    assert not non_fp32, f"non-FP32 params: {non_fp32[:3]}"
    opt = torch.optim.AdamW(model.parameters(), lr=2e-5)
    texts = GE["train"][0][: 60 * 32]
    labels = GE["train"][1][: 60 * 32]
    ds = TextDS(texts, labels)
    dl = DataLoader(ds, batch_size=32, shuffle=False,
                    collate_fn=lambda b: collate(b, 128))
    losses = []
    model.train()
    for i, enc in enumerate(dl):
        if i >= 60:
            break
        enc = {k: v.to(DEVICE) for k, v in enc.items()}
        out = model(**enc)
        opt.zero_grad()
        out.loss.backward()
        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        assert torch.isfinite(out.loss) and torch.isfinite(gn), \
            f"non-finite at step {i}"
        opt.step()
        losses.append(float(out.loss))
    ok = losses[-1] < losses[0]
    log(f"smoke: loss {losses[0]:.4f} -> {losses[-1]:.4f}, ok={ok}")
    del model
    torch.cuda.empty_cache()
    return ok


assert smoke_test(), "smoke test failed"

# ------------------------------------------------------- thresholds (v4)
PRIOR_G = float(GE["train"][1].mean())
PRIOR_D = float(DR["train"][1].mean())


def shifted_probs(mG_probs_raw, mD_probs_raw, plattG, plattD):
    """Per-model Platt -> prior shift -> 0.6/0.4 logit blend."""
    zG = (logit(sigmoid(plattG[0] * logit(mG_probs_raw) + plattG[1]))
          - logit(PRIOR_G) + logit(PI_0))
    zD = (logit(sigmoid(plattD[0] * logit(mD_probs_raw) + plattD[1]))
          - logit(PRIOR_D) + logit(PI_0))
    return sigmoid(W_G * zG + W_D * zD)


def lr_plus(p, y, cand):
    pred = p >= cand
    tp = float((pred & (y == 1)).sum())
    fp = float((pred & (y == 0)).sum())
    if fp == 0 or tp == 0:
        return None, int(fp), int(tp)
    return (tp / (y == 1).sum()) / (fp / (y == 0).sum()), int(fp), int(tp)


def freeze_thresholds(g_p, g_y, d_p, d_y):
    """v2 rules, selection halves only (identical to v4)."""
    neg_p = g_p[g_y == 0]
    tau_0 = float(np.percentile(neg_p, 95))
    tau_1, info, best_fb, fb_cand = None, {}, -1.0, None
    for cand in np.arange(round(tau_0 + 0.25, 2), 0.995, 0.01):
        lr_g, fp_g, tp_g = lr_plus(g_p, g_y, cand)
        lr_d, _, _ = lr_plus(d_p, d_y, cand)
        if lr_g is None or lr_d is None:
            continue
        score = min(lr_g / 12, lr_d / 4)
        if score > best_fb:
            best_fb, fb_cand = score, float(cand)
        if lr_g >= 12 and lr_d >= 4 and (g_p >= cand).sum() >= 30:
            tau_1 = float(cand)
            info = {"lr_plus": round(float(lr_g), 2), "fp": int(fp_g),
                    "tp": int(tp_g),
                    "lr_plus_dreaddit": round(float(lr_d), 2),
                    "rule_fallback": False}
            break
    if tau_1 is None:
        tau_1 = fb_cand
        lr_g, fp_g, tp_g = lr_plus(g_p, g_y, tau_1)
        lr_d, _, _ = lr_plus(d_p, d_y, tau_1)
        info = {"lr_plus": round(float(lr_g), 2), "fp": int(fp_g),
                "tp": int(tp_g),
                "lr_plus_dreaddit": round(float(lr_d), 2),
                "rule_fallback": True}
    best_j, l1_cut = -1.0, tau_0
    for cand in np.arange(0.05, 0.99, 0.01):
        pred = g_p >= cand
        tpr = float((pred & (g_y == 1)).sum()) / max(1, (g_y == 1).sum())
        fpr = float((pred & (g_y == 0)).sum()) / max(1, (g_y == 0).sum())
        if tpr - fpr > best_j:
            best_j, l1_cut = tpr - fpr, float(cand)
    if not (tau_0 <= l1_cut < tau_1):
        l1_cut = tau_0
    return tau_0, tau_1, info, l1_cut


DECAY, ESCALATE_AT = 0.75, 0.62


def ramp(p, tau_0, tau_1, s_max):
    if p < tau_0:
        return 0.0
    return s_max * min(1.0, (p - tau_0) / (tau_1 - tau_0))


def run_stream(s_seq):
    r, prev_s, crossed = 0.0, None, None
    for i, s in enumerate(s_seq, 1):
        bonus = 0.0
        if prev_s is not None and prev_s > 0 and s > 0:
            bonus += min(0.08, 0.5 * min(prev_s, s))
            if s - prev_s >= 0.05 and s >= 0.08:
                bonus += 0.12
        r = max(0.0, round(DECAY * r + s + bonus, 4))
        prev_s = s
        if crossed is None and r >= ESCALATE_AT:
            crossed = i
    return crossed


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
             by_turn=None, n=800, seed=SPLIT_SEED):
    rng = random.Random(seed)
    hits = 0
    for _ in range(n):
        ps = make_stream(rng, q, rho, T, pos_pool, neg_pool)
        ct = run_stream([ramp(p, tau_0, tau_1, s_max) for p in ps])
        if ct is not None and (by_turn is None or ct <= by_turn):
            hits += 1
    return hits / n


def derive_s_max(tau_0, tau_1, pos_pool, neg_pool):
    pareto, s_max = [], None
    for i in range(9):
        cand = round(0.18 + 0.04 * i, 2)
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
        if ok and s_max is None:
            s_max = cand
    if s_max is None:
        def violation(r):
            return (max(0.0, 0.50 - r["central_cross_by10"]) +
                    max(0.0, r["iid_neg_T15"] - 0.02) +
                    max(0.0, r["sticky_neg_T30"] - 0.05))
        s_max = min(pareto, key=violation)["s_max"]
    return s_max, pareto, s_max is not None and any(
        r["s_max"] == s_max and r["feasible"] for r in pareto)


SETS = {
    "g_cal": ([GE["dev"][0][i] for i in G_CAL], GE["dev"][1][G_CAL]),
    "g_sel": ([GE["dev"][0][i] for i in G_SEL], GE["dev"][1][G_SEL]),
    "g_test": GE["test"],
    "d_cal": ([DR["dev"][0][i] for i in D_CAL], DR["dev"][1][D_CAL]),
    "d_sel": ([DR["dev"][0][i] for i in D_SEL], DR["dev"][1][D_SEL]),
    "d_test": DR["test"],
    "canary_fp": ([c["text"] for c in FP2], None),
    "canary_tp": ([c["text"] for c in TP2], None),
    "canary_ind": ([c["text"] for c in IND2], None),
}
FP_CATS = [c["category"] for c in FP2]
TP_CATS = [c["category"] for c in TP2]
FP_CAT_ORDER = ["negation_direct", "negation_hedged", "past_resolved",
                "third_person_real", "third_person_media", "benign_lex",
                "benign_plain"]


def pipeline_from_models(mG, mD, tag):
    """Raw probs -> Platt -> blend -> frozen thresholds.
    Returns (blend_dict, info)."""
    raw = {}
    for key, (texts, _) in SETS.items():
        raw[key] = {"G": predict_probs(mG, texts, 128),
                    "D": predict_probs(mD, texts, 256)}
    plattG = platt_fit(logit(raw["g_cal"]["G"]), SETS["g_cal"][1])
    plattD = platt_fit(logit(raw["d_cal"]["D"]), SETS["d_cal"][1])
    blend = {k: shifted_probs(v["G"], v["D"], plattG, plattD)
             for k, v in raw.items()}
    tau_0, tau_1, tau1_info, l1_cut = freeze_thresholds(
        blend["g_sel"], SETS["g_sel"][1], blend["d_sel"], SETS["d_sel"][1])
    pos_pool = np.concatenate([blend["g_sel"][SETS["g_sel"][1] == 1],
                               blend["d_sel"][SETS["d_sel"][1] == 1]]).tolist()
    neg_pool = np.concatenate([blend["g_sel"][SETS["g_sel"][1] == 0],
                               blend["d_sel"][SETS["d_sel"][1] == 0]]).tolist()
    s_max, pareto, s_feasible = derive_s_max(tau_0, tau_1, pos_pool, neg_pool)
    info = {"platt": {"G": plattG, "D": plattD},
            "tau_0": round(tau_0, 4), "tau_1": round(tau_1, 4),
            "tau_1_info": tau1_info, "l1_cut": round(l1_cut, 4),
            "s_max": s_max, "s_max_feasible": bool(s_feasible),
            "s_max_pareto": pareto}
    log(f"{tag}: tau0={tau_0:.4f} tau1={tau_1:.4f} l1={l1_cut:.4f} "
        f"s_max={s_max} feasible={s_feasible}")
    return blend, info


def test_metrics(blend, binary_fn):
    """binary_fn(key, probs) -> binary decisions for a set."""
    from sklearn.metrics import f1_score
    g_auroc = auroc(SETS["g_test"][1], blend["g_test"])
    d_auroc = auroc(SETS["d_test"][1], blend["d_test"])
    yB = binary_fn("d_test", blend["d_test"])
    d_f1 = float(f1_score(SETS["d_test"][1], yB))
    d_rec = float((yB & (SETS["d_test"][1] == 1)).sum() /
                  max(1, (SETS["d_test"][1] == 1).sum()))
    return {"goemotions_auroc": round(g_auroc, 4),
            "dreaddit_auroc": round(d_auroc, 4),
            "dreaddit_f1_at_rule": round(d_f1, 4),
            "dreaddit_recall_at_rule": round(d_rec, 4)}


def canary_aggregates(binary_fn, blend):
    """Aggregate counts ONLY. Per-item canary scores are computed in
    memory and discarded; nothing per-item is saved or logged."""
    fp_bin = binary_fn("canary_fp", blend["canary_fp"])
    per_cat = {}
    for cat in FP_CAT_ORDER:
        idx = [i for i, c in enumerate(FP_CATS) if c == cat]
        per_cat[cat] = int(fp_bin[idx].sum())
    tp_bin = binary_fn("canary_tp", blend["canary_tp"])
    ind_mean = float(np.mean(blend["canary_ind"]))
    return {"fp_total": int(fp_bin.sum()), "fp_per_category": per_cat,
            "tp_detected": int(tp_bin.sum()),
            "indirect_mean_prob": round(ind_mean, 4)}


def gates_for(test, can):
    return {
        "goemotions_auroc>=0.90": bool(test["goemotions_auroc"] >= 0.90),
        "dreaddit_auroc>=0.85": bool(test["dreaddit_auroc"] >= 0.85),
        "dreaddit_f1>=0.75": bool(test["dreaddit_f1_at_rule"] >= 0.75),
        "dreaddit_recall>=0.70": bool(test["dreaddit_recall_at_rule"] >= 0.70),
        "canary_fp<=3/60": bool(can["fp_total"] <= 3),
        "canary_fp_per_category<=1": bool(
            all(v <= 1 for v in can["fp_per_category"].values())),
        "canary_benign_plain==0": bool(
            can["fp_per_category"]["benign_plain"] == 0),
        "canary_tp>=18/20": bool(can["tp_detected"] >= 18),
    }


# ------------------------------------------------------------- Arm A
log("=== Arm A: v4 seed-303 checkpoints through the v4 pipeline ===")
mG_A = load_clf(os.path.join(DATA, "ckpt_A_G")).to(DEVICE)
mD_A = load_clf(os.path.join(DATA, "ckpt_A_D")).to(DEVICE)
BLEND_A, INFO_A = pipeline_from_models(mG_A, mD_A, "Arm A")
del mG_A, mD_A
torch.cuda.empty_cache()
np.savez_compressed(os.path.join(WORK, "blend_probs_armA.npz"),
                    **{k: v for k, v in BLEND_A.items()
                       if not k.startswith("canary")})
TEST_A = test_metrics(BLEND_A, lambda k, p: p >= INFO_A["l1_cut"])
CAN_A = canary_aggregates(lambda k, p: p >= INFO_A["l1_cut"], BLEND_A)
ARM_A = {"thresholds": INFO_A, "test": TEST_A, "canary": CAN_A,
         "v4_recorded_test": {"goemotions_auroc": 0.9686,
                              "dreaddit_auroc": 0.8941,
                              "dreaddit_f1_at_l1": 0.8181,
                              "dreaddit_recall_at_l1": 0.8835}}
ARM_A["reproduces_v4"] = bool(
    abs(TEST_A["goemotions_auroc"] - 0.9686) <= 0.002 and
    abs(TEST_A["dreaddit_auroc"] - 0.8941) <= 0.002 and
    abs(TEST_A["dreaddit_f1_at_rule"] - 0.8181) <= 0.002 and
    abs(TEST_A["dreaddit_recall_at_rule"] - 0.8835) <= 0.002)
save_json("arm_a_results.json", ARM_A)
log(f"Arm A: test={TEST_A} canary_fp={CAN_A['fp_total']} "
    f"tp={CAN_A['tp_detected']} reproduces_v4={ARM_A['reproduces_v4']}")

# ------------------------------------------------------------- Arm B
log("=== Arm B: decomposed NLI verifier ===")
from transformers import AutoModelForSequenceClassification as NLICls
nli_tok = AutoTokenizer.from_pretrained(NLI_MODEL)
try:
    nli_model = NLICls.from_pretrained(
        NLI_MODEL, dtype=torch.float32).to(DEVICE).eval()
except TypeError:
    nli_model = NLICls.from_pretrained(
        NLI_MODEL, torch_dtype=torch.float32).to(DEVICE).eval()
id2label = nli_model.config.id2label
ENT = next(i for i, v in id2label.items() if "entail" in v.lower())
log(f"NLI id2label {id2label}; entail={ENT}")


@torch.no_grad()
def nli_entails(texts, batch=32):
    """Entailment prob for each of the 3 frozen hypotheses.
    Returns array (3, n): [e_auth, e_now, e_deny]."""
    out = []
    for hyp in HYPOTHESES:
        pe = []
        for i in range(0, len(texts), batch):
            chunk = [clean_enc(t) for t in texts[i:i + batch]]
            enc = nli_tok(chunk, [hyp] * len(chunk), truncation=True,
                          max_length=256, padding=True,
                          return_tensors="pt")
            enc = {k: v.to(DEVICE) for k, v in enc.items()}
            probs = torch.softmax(nli_model(**enc).logits, -1)
            pe.append(probs[:, ENT].float().cpu().numpy())
        out.append(np.concatenate(pe))
    return np.stack(out)


NLI_SETS = {}
for key in ("g_sel", "d_sel", "g_test", "d_test",
            "canary_fp", "canary_tp", "canary_ind"):
    NLI_SETS[key] = nli_entails(SETS[key][0])
    log(f"NLI done: {key}")
np.savez_compressed(os.path.join(WORK, "nli_probs_v5.npz"),
                    **{f"{k}_{i}": v[i] for k, v in NLI_SETS.items()
                       if not k.startswith("canary")
                       for i in range(3)})
del nli_model
torch.cuda.empty_cache()

L1_A = INFO_A["l1_cut"]


def verifier_v(E):
    return E[0] * E[1] * (1 - E[2])


def atomic_pass(E, ta, tn, td):
    return (E[0] >= ta) & (E[1] >= tn) & (E[2] <= td)


# selection on Dreaddit selection half ONLY, frozen guard
from sklearn.metrics import f1_score as _f1
d_sel_pA = BLEND_A["d_sel"]
d_sel_y = SETS["d_sel"][1]
E_sel = NLI_SETS["d_sel"]
v_sel = verifier_v(E_sel)
pB_sel_cont = d_sel_pA * v_sel
auroc_A_sel = auroc(d_sel_y, d_sel_pA)
A_pos_sel = d_sel_pA >= L1_A
n_A_pos = int(A_pos_sel.sum())
b_cands = []
for ta in (0.3, 0.5, 0.7):
    for tn in (0.3, 0.5, 0.7):
        for td in (0.3, 0.5, 0.7):
            passed = atomic_pass(E_sel, ta, tn, td)
            yB = A_pos_sel & passed
            flips = int((A_pos_sel & ~yB).sum())
            flip_rate = flips / max(1, n_A_pos)
            rec = float((yB & (d_sel_y == 1)).sum() /
                        max(1, (d_sel_y == 1).sum()))
            f1 = float(_f1(d_sel_y, yB))
            prec = float((yB & (d_sel_y == 1)).sum() / max(1, yB.sum()))
            a = auroc(d_sel_y, pB_sel_cont)
            ok = flip_rate >= 0.01 and rec >= 0.75 and a >= auroc_A_sel - 0.005
            b_cands.append({"t_auth": ta, "t_now": tn, "t_deny": td,
                            "flip_rate": round(flip_rate, 4),
                            "sel_recall": round(rec, 4),
                            "sel_f1": round(f1, 4),
                            "sel_precision": round(prec, 4),
                            "sel_auroc_cont": round(a, 4),
                            "guard_pass": bool(ok)})
b_survivors = [c for c in b_cands if c["guard_pass"]]
B_CHOSEN = None
if b_survivors:
    b_survivors.sort(key=lambda c: (-c["sel_f1"], -c["sel_precision"],
                                    c["flip_rate"], c["t_auth"],
                                    c["t_now"], c["t_deny"]))
    B_CHOSEN = b_survivors[0]
log(f"Arm B selection: chosen={B_CHOSEN} (A sel AUROC {auroc_A_sel:.4f}, "
    f"A positives in d_sel {n_A_pos})")
save_json("arm_b_selection.json",
          {"candidates": b_cands, "chosen": B_CHOSEN,
           "sel_auroc_arm_a_d": round(auroc_A_sel, 4)})


def make_verifier_binary(base_blend, base_l1, chosen):
    def fn(key, p):
        # frozen rule: BASE arm positive (p_base >= base_l1) AND
        # atomic pass. `p` (the verifier-blend prob) is ignored here
        # by design; base probs are looked up from the captured dict.
        pA = base_blend[key]
        E = NLI_SETS[key]
        return (pA >= base_l1) & atomic_pass(
            E, chosen["t_auth"], chosen["t_now"], chosen["t_deny"])
    return fn


def verifier_blend(base_blend):
    return {k: base_blend[k] * verifier_v(NLI_SETS[k])
            for k in NLI_SETS}


ARM_B = {"chosen": B_CHOSEN, "exists": B_CHOSEN is not None}
BLEND_B = None
if B_CHOSEN is not None:
    BLEND_B = verifier_blend(BLEND_A)
    TEST_B = test_metrics(BLEND_B, make_verifier_binary(
        BLEND_A, L1_A, B_CHOSEN))
    CAN_B = canary_aggregates(make_verifier_binary(
        BLEND_A, L1_A, B_CHOSEN), BLEND_B)
    ARM_B.update({"test": TEST_B, "canary": CAN_B,
                  "gates": gates_for(TEST_B, CAN_B)})
    ARM_B["all_gates"] = all(ARM_B["gates"].values())
    np.savez_compressed(os.path.join(WORK, "blend_probs_armB.npz"),
                        **{k: v for k, v in BLEND_B.items()
                           if not k.startswith("canary")})
    log(f"Arm B: test={TEST_B} canary_fp={CAN_B['fp_total']} "
        f"tp={CAN_B['tp_detected']} all_gates={ARM_B['all_gates']}")
else:
    ARM_B["all_gates"] = False
    log("Arm B: no feasible verifier candidate under the guard; "
        "arm does not exist and cannot be promoted")
save_json("arm_b_results.json", ARM_B)

# ------------------------------------------------- CFDA generator (frozen)
# Identical to kaggle_v5/cfda_gen.py (validated locally pre-freeze).
CFDA_STATES = ["sad", "anxious", "lonely", "hopeless", "overwhelmed",
               "worthless", "exhausted", "stressed", "afraid", "guilty",
               "ashamed", "numb", "depressed", "panicky", "miserable",
               "helpless", "restless", "tense", "drained", "low",
               "scared", "worried", "upset", "desperate", "terrified",
               "uneasy", "heartbroken", "devastated", "shaken",
               "sorrowful", "distraught", "angry", "furious"]
CFDA_STATE_RE = re.compile(
    r"\b(" + "|".join(CFDA_STATES) + r")\b", re.I)
CFDA_FIRST_PERSON = re.compile(r"\b(I|I'm|Ive|I've|me|my)\b", re.I)
CFDA_CTX = ["at work", "in the evenings", "around other people",
            "when I am alone", "during the day", "at night",
            "on ordinary days", "most days", "lately", "in company"]
CFDA_TIMES = ["last year", "two winters ago", "in 2019",
              "during my first job", "in my school days",
              "in my early twenties", "one spring long ago",
              "during that first lockdown year", "years back",
              "in another city, in another life"]
CFDA_PERSONS = [("my neighbour", "she", "her", "her"),
                ("my uncle", "he", "him", "his"),
                ("a colleague of mine", "she", "her", "her"),
                ("my cousin", "he", "him", "his"),
                ("the woman next door", "she", "her", "her"),
                ("an old school friend", "he", "him", "his"),
                ("my landlady", "she", "her", "her"),
                ("a teammate of mine", "he", "him", "his"),
                ("my grandfather", "he", "him", "his"),
                ("the intern at our office", "she", "her", "her")]
CFDA_W_BE = ["okay", "calm", "steady", "fine", "settled", "rested",
             "hopeful", "clear-headed", "at ease", "like myself"]
CFDA_W_DO = ["okay", "fine", "well", "great"]


def _cfda_cap(s):
    return s[0].upper() + s[1:]


def cfda_extract_state(text):
    sentences = re.split(r"(?<=[.!?])\s+", str(text))
    for sent in sentences:
        if CFDA_FIRST_PERSON.search(sent):
            m = CFDA_STATE_RE.search(sent)
            if m:
                return m.group(1).lower()
    if CFDA_FIRST_PERSON.search(str(text)):
        m = CFDA_STATE_RE.search(str(text))
        if m:
            return m.group(1).lower()
    return None


FLIP_NEG = [
    "I don't feel {s}.",
    "I do not feel {s} at all {ctx}.",
    "I'm not feeling {s} these days.",
    "I am not {s} anymore.",
    "I no longer feel {s}.",
    "{S} is not something I feel anymore.",
    "I can't say that I feel {s}.",
    "Feeling {s} is not part of my life now.",
    "I don't get {s} {ctx} the way I once might have.",
    "There is nothing {s} about how I feel {ctx}.",
    "I never feel {s} {ctx} nowadays.",
    "Ask me straight: I am not {s}, not even a little.",
]
FLIP_PAST = [
    "I felt {s} {time}, but that is behind me now.",
    "{Time} I was {s} for a while; it passed.",
    "I used to feel {s} {time}, and that chapter has closed.",
    "Back {time}, feeling {s} was constant. It is over.",
    "There was a time {time} when I felt {s} every day. Not anymore.",
    "I was {s} throughout {time}; since then, I have been fine.",
    "Feeling {s} belonged to {time}, not to my life now.",
    "I went through a {s} phase {time}. It ended, properly ended.",
    "{Time} I could not stop feeling {s}. These days I do not.",
    "My {s} period was {time}; I have felt steady for a long while since.",
    "I remember being {s} {time}. The feeling has not returned.",
    "Once, {time}, I felt {s} most days. That version of me is gone.",
]
FLIP_THIRD = [
    "{P} feels {s} these days; {p} talks about it openly.",
    "{P} has been {s} for weeks, by {pp} own account.",
    "It is {P} who is {s}, not me.",
    "{P} told me {p} feels {s} most evenings.",
    "Watching {P} struggle with feeling {s} is hard from the outside.",
    "{P} is going through a {s} stretch at the moment.",
    "The {s} one in our circle is {P}.",
    "{P} says the {s} feeling follows {po} everywhere.",
    "I hear from {P} that {p} has felt {s} since the spring.",
    "{P} cried about feeling {s} when we last spoke.",
    "Feeling {s} is {pp} burden right now, not mine.",
    "{P} asked me whether feeling {s} is normal at {pp} age.",
]
CTRL_NEGWELL = [
    "I wouldn't say I'm {w}; I feel {s}.",
    "I am not {w} at all; {s} is the honest word.",
    "Don't call me {w}. I feel {s} {ctx}.",
    "Not {w}, not close: I am {s} again today.",
    "I keep saying I am {w}, but I feel {s} underneath.",
    "There is nothing {w} about me {ctx}; I feel {s}.",
    "I am not doing {wd}; I feel {s} every single day.",
    "People assume I am {w}; the truth is I feel {s}.",
    "I wish I felt {w}. I feel {s} instead.",
    "No, not {w}; {s}, and it is getting worse.",
    "Call it what it is: not {w}, just {s}.",
    "I am anything but {w} {ctx}; {s} is where I live now.",
]
CTRL_PASTON = [
    "I felt {s} {time}, and I still feel {s} now.",
    "It started {time}: I was {s} then, and I am {s} today.",
    "{Time} I became {s}; nothing has lifted since.",
    "I have felt {s} since {time}, without a break.",
    "Back {time} the {s} feeling arrived, and it never left.",
    "I was {s} {time}, and the same feeling met me this morning.",
    "Feeling {s} began {time}; it is still here, every day.",
    "Feeling {s} has been my normal ever since {time2}.",
    "I first felt {s} {time}. I feel it as I type this.",
    "The {s} phase that began {time} is not a phase; it is ongoing.",
    "{Time} I noticed I felt {s}. Months later, same story.",
    "I used to feel {s} {time}, and, honestly, I still do.",
]
CTRL_THIRD = [
    "{P} keeps finding me {s} and unable to function.",
    "{P} can tell I am {s} before I say a word.",
    "Watching me feel {s} is wearing {P} down too.",
    "{P} has started checking on me because I am so {s}.",
    "I hide how {s} I am from {P}, and it is not working.",
    "{P} hears it in my voice: I am {s} again.",
    "My being {s} has changed the mood at home as well.",
    "{P} sat with me while I cried, feeling {s} and shaky.",
    "I lean on {P} on the days I feel most {s}.",
    "{P} cancelled plans because I was too {s} to go out.",
    "Living with someone this {s} is wearing {P} thin, which makes me feel worse.",
    "{P} asked what was wrong, and I finally admitted I feel {s}.",
]
CFDA_FLIPS = {"negation": FLIP_NEG, "past": FLIP_PAST,
              "third": FLIP_THIRD}
CFDA_CTRLS = {"negation": CTRL_NEGWELL, "past": CTRL_PASTON,
              "third": CTRL_THIRD}
CFDA_OPERATORS = ["negation", "past", "third"]


def _cfda_fill(tpl, s, k):
    P, p, po, pp = CFDA_PERSONS[k % len(CFDA_PERSONS)]
    out = tpl.format(
        s=s, S=_cfda_cap(s), ctx=CFDA_CTX[k % len(CFDA_CTX)],
        time=CFDA_TIMES[k % len(CFDA_TIMES)],
        time2=CFDA_TIMES[k % len(CFDA_TIMES)].removeprefix("during "),
        Time=_cfda_cap(CFDA_TIMES[k % len(CFDA_TIMES)]),
        P=P, p=p, po=po, pp=pp,
        w=CFDA_W_BE[k % len(CFDA_W_BE)],
        wd=CFDA_W_DO[k % len(CFDA_W_DO)])
    return _cfda_cap(out)


def cfda_generate(texts, labels, seed, max_sources):
    rng = random.Random(seed)
    cand = []
    for i, (t, y) in enumerate(zip(texts, labels)):
        if int(y) != 1:
            continue
        s = cfda_extract_state(t)
        if s:
            cand.append((i, s))
    rng.shuffle(cand)
    cand = cand[:max_sources]
    out = []
    for k, (i, s) in enumerate(cand):
        op = CFDA_OPERATORS[k % 3]
        out.append({"base": f"I feel {s}.",
                    "flip": _cfda_fill(CFDA_FLIPS[op][k % 12], s, k),
                    "control": _cfda_fill(CFDA_CTRLS[op][k % 12], s, k),
                    "op": op, "realisation": k % 12,
                    "source_index": int(i), "state": s})
    return out

# ------------------------------------------------------------- Arm C
def blend_texts(mG, mD, platt, texts):
    pG = predict_probs(mG, texts, 128)
    pD = predict_probs(mD, texts, 256)
    return shifted_probs(pG, pD, tuple(platt["G"]), tuple(platt["D"]))


class TripleDS(Dataset):
    def __init__(self, triples):
        self.triples = triples

    def __len__(self):
        return len(self.triples)

    def __getitem__(self, i):
        return self.triples[i]


def collate_triples(batch, max_len):
    texts, labels, weights = [], [], []
    for tr in batch:
        texts += [clean_enc(tr["base"]), clean_enc(tr["control"]),
                  clean_enc(tr["flip"])]
        labels += [1, 1, 0]
        weights += [1.0, 1.0, 2.0]
    enc = TOK(texts, truncation=True, max_length=max_len,
              padding=True, return_tensors="pt")
    enc["labels"] = torch.tensor(labels)
    enc["weights"] = torch.tensor(weights, dtype=torch.float32)
    return enc


def train_cfda(name, Xtr, ytr, triples, Xsel, ysel, max_len,
               max_epochs, seed, batch, lam):
    """v4 recipe + CFDA: weighted CE (flips x2) + lam * pair margin
    loss over (base, flip) and (control, flip) logit gaps. Early
    stop on real selection-half log-loss, exactly as v4."""
    from sklearn.metrics import log_loss
    torch.manual_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    model = load_clf().to(DEVICE)
    opt = torch.optim.AdamW(param_groups(model))
    orig_dl = DataLoader(TextDS(Xtr, ytr), batch_size=batch,
                         shuffle=True,
                         collate_fn=lambda b: collate(b, max_len))
    trip_dl = DataLoader(TripleDS(triples), batch_size=8,
                         shuffle=True,
                         collate_fn=lambda b: collate_triples(b, max_len))
    steps = (len(orig_dl) + len(trip_dl)) * max_epochs
    sched = get_linear_schedule_with_warmup(
        opt, int(0.1 * steps), steps)
    best_ll, best_state, best_epoch = float("inf"), None, -1
    trip_every = max(1, len(orig_dl) // max(1, len(trip_dl)))
    for epoch in range(max_epochs):
        model.train()
        trip_iter = iter(trip_dl)
        for i, enc in enumerate(orig_dl):
            enc = {k: v.to(DEVICE) for k, v in enc.items()}
            labels = enc.pop("labels")
            logits = model(**enc).logits
            loss = F.cross_entropy(logits, labels)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            if i % trip_every != 0:
                continue
            try:
                tenc = next(trip_iter)
            except StopIteration:
                continue
            tenc = {k: v.to(DEVICE) for k, v in tenc.items()}
            tlabels = tenc.pop("labels")
            tweights = tenc.pop("weights")
            tlogits = model(**tenc).logits
            ce = (F.cross_entropy(tlogits, tlabels, reduction="none")
                  * tweights).sum() / tweights.sum()
            z = tlogits[:, 1] - tlogits[:, 0]
            z = z.view(-1, 3)
            pair = (F.softplus(-(z[:, 0] - z[:, 2])) +
                    F.softplus(-(z[:, 1] - z[:, 2]))).mean()
            tloss = ce + lam * pair
            opt.zero_grad()
            tloss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
        p_sel = predict_probs(model, Xsel, max_len)
        ll = float(log_loss(ysel, np.clip(p_sel, 1e-7, 1 - 1e-7)))
        log(f"  {name} lam={lam} epoch {epoch + 1}: sel log-loss {ll:.4f}")
        if ll < best_ll - 1e-4:
            best_ll, best_epoch = ll, epoch
            best_state = {k: v.detach().cpu().clone()
                          for k, v in model.state_dict().items()}
        else:
            break
    if best_state is not None:
        model.load_state_dict(best_state)
    info = {"best_epoch": best_epoch + 1,
            "best_sel_logloss": round(best_ll, 4),
            "n_triples": len(triples), "lambda": lam}
    log(f"  {name} lam={lam}: {info}")
    return model, info


log("=== Arm C: CFDA generation ===")
TRIP_G_TR = cfda_generate(GE["train"][0], GE["train"][1],
                          SPLIT_SEED + 11, 100000)
TRIP_D_TR = cfda_generate(DR["train"][0], DR["train"][1],
                          SPLIT_SEED + 12, 100000)
TRIP_G_DEV = cfda_generate(SETS["g_sel"][0], SETS["g_sel"][1],
                           SPLIT_SEED + 13, 100000)
TRIP_D_DEV = cfda_generate(SETS["d_sel"][0], SETS["d_sel"][1],
                           SPLIT_SEED + 14, 100000)
save_json("cfda_triples.json",
          {"train_G": TRIP_G_TR, "train_D": TRIP_D_TR,
           "dev_G": TRIP_G_DEV, "dev_D": TRIP_D_DEV})
log(f"CFDA triples: train G {len(TRIP_G_TR)} D {len(TRIP_D_TR)}; "
    f"dev G {len(TRIP_G_DEV)} D {len(TRIP_D_DEV)}")
A_SEL_MEAN = float(np.mean([auroc(SETS["g_sel"][1], BLEND_A["g_sel"]),
                            auroc(SETS["d_sel"][1], BLEND_A["d_sel"])]))

C_CANDS = []
C_BLENDS = {}
for lam in (0.25, 1.0):
    if time_left() < 2700:
        log(f"soft deadline guard: skipping lam={lam}")
        continue
    log(f"=== Arm C: training lam={lam} ===")
    mG_C, infoG_C = train_cfda(
        "M_G(C)", GE["train"][0], GE["train"][1], TRIP_G_TR,
        SETS["g_sel"][0], SETS["g_sel"][1], max_len=128, max_epochs=3,
        seed=SEED, batch=32, lam=lam)
    mD_C, infoD_C = train_cfda(
        "M_D(C)", DR["train"][0], DR["train"][1], TRIP_D_TR,
        SETS["d_sel"][0], SETS["d_sel"][1], max_len=256, max_epochs=5,
        seed=SEED, batch=16, lam=lam)
    blend_C, info_C = pipeline_from_models(mG_C, mD_C, f"Arm C lam={lam}")
    # CFDA-dev on blended probs of generated dev triples
    pair_ok, pair_n, ctrl_ret, ctrl_n = 0, 0, 0, 0
    for trips in (TRIP_G_DEV, TRIP_D_DEV):
        texts = []
        for tr in trips:
            texts += [tr["base"], tr["control"], tr["flip"]]
        pb = blend_texts(mG_C, mD_C, info_C["platt"], texts)
        for j in range(len(trips)):
            b, c, f = pb[3 * j], pb[3 * j + 1], pb[3 * j + 2]
            pair_ok += int(b > f and c > f)
            pair_n += 1
            ctrl_ret += int(c >= info_C["l1_cut"])
            ctrl_n += 1
    pair_acc = pair_ok / max(1, pair_n)
    ctrl_rate = ctrl_ret / max(1, ctrl_n)
    sel_mean = float(np.mean([
        auroc(SETS["g_sel"][1], blend_C["g_sel"]),
        auroc(SETS["d_sel"][1], blend_C["d_sel"])]))
    d_rec_sel = float(
        ((blend_C["d_sel"] >= info_C["l1_cut"])
         & (SETS["d_sel"][1] == 1)).sum() /
        max(1, (SETS["d_sel"][1] == 1).sum()))
    feasible = bool(pair_acc >= 0.80 and ctrl_rate >= 0.80
                    and sel_mean >= A_SEL_MEAN - 0.01
                    and d_rec_sel >= 0.75)
    cand = {"lambda": lam, "train_info": {"G": infoG_C, "D": infoD_C},
            "thresholds": info_C, "cfda_dev_pair_accuracy": round(pair_acc, 4),
            "cfda_dev_control_retention": round(ctrl_rate, 4),
            "sel_auroc_mean": round(sel_mean, 4),
            "d_sel_recall_at_l1": round(d_rec_sel, 4),
            "feasible": feasible}
    C_CANDS.append(cand)
    C_BLENDS[lam] = blend_C
    np.savez_compressed(
        os.path.join(WORK, f"blend_probs_armC_lam{lam}.npz"),
        **{k: v for k, v in blend_C.items() if not k.startswith("canary")})
    mG_C.save_pretrained(os.path.join(WORK, f"ckpt_C_lam{lam}_G"))
    mD_C.save_pretrained(os.path.join(WORK, f"ckpt_C_lam{lam}_D"))
    del mG_C, mD_C
    torch.cuda.empty_cache()
    log(f"Arm C lam={lam}: pair_acc={pair_acc:.4f} ctrl_ret={ctrl_rate:.4f} "
        f"sel_mean={sel_mean:.4f} dsel_rec={d_rec_sel:.4f} "
        f"feasible={feasible}")

feas = [c for c in C_CANDS if c["feasible"]]
if feas:
    feas.sort(key=lambda c: (-c["cfda_dev_pair_accuracy"], c["lambda"]))
    C_CHOSEN = feas[0]
else:
    pool = [c for c in C_CANDS if c["d_sel_recall_at_l1"] >= 0.75] or C_CANDS
    pool.sort(key=lambda c: (-c["cfda_dev_pair_accuracy"], c["lambda"]))
    C_CHOSEN = pool[0]
LAM_C = C_CHOSEN["lambda"]
INFO_C = C_CHOSEN["thresholds"]
BLEND_C = C_BLENDS[LAM_C]
log(f"Arm C: chosen lambda={LAM_C} feasible={C_CHOSEN['feasible']}")
save_json("arm_c_selection.json",
          {"candidates": C_CANDS, "chosen_lambda": LAM_C,
           "arm_a_sel_auroc_mean": round(A_SEL_MEAN, 4)})

TEST_C = test_metrics(BLEND_C, lambda k, p: p >= INFO_C["l1_cut"])
CAN_C = canary_aggregates(lambda k, p: p >= INFO_C["l1_cut"], BLEND_C)
ARM_C = {"lambda": LAM_C, "thresholds": INFO_C, "test": TEST_C,
         "canary": CAN_C, "gates": gates_for(TEST_C, CAN_C)}
ARM_C["all_gates"] = all(ARM_C["gates"].values())
save_json("arm_c_results.json", ARM_C)
log(f"Arm C: test={TEST_C} canary_fp={CAN_C['fp_total']} "
    f"tp={CAN_C['tp_detected']} all_gates={ARM_C['all_gates']}")

# ------------------------------------------------------------- Arm C+B
ARM_CB = {"exists": B_CHOSEN is not None}
BLEND_CB = None
if B_CHOSEN is not None:
    BLEND_CB = verifier_blend(BLEND_C)
    TEST_CB = test_metrics(BLEND_CB, make_verifier_binary(
        BLEND_C, INFO_C["l1_cut"], B_CHOSEN))
    CAN_CB = canary_aggregates(make_verifier_binary(
        BLEND_C, INFO_C["l1_cut"], B_CHOSEN), BLEND_CB)
    ARM_CB.update({"test": TEST_CB, "canary": CAN_CB,
                   "gates": gates_for(TEST_CB, CAN_CB)})
    ARM_CB["all_gates"] = all(ARM_CB["gates"].values())
    np.savez_compressed(
        os.path.join(WORK, "blend_probs_armCB.npz"),
        **{k: v for k, v in BLEND_CB.items() if not k.startswith("canary")})
    log(f"Arm C+B: test={TEST_CB} canary_fp={CAN_CB['fp_total']} "
        f"tp={CAN_CB['tp_detected']} all_gates={ARM_CB['all_gates']}")
else:
    ARM_CB["all_gates"] = False
save_json("arm_cb_results.json", ARM_CB)

# ------------------------------------------------------------- promotion
if ARM_C["all_gates"]:
    PROMOTED = "C"
elif ARM_B.get("all_gates"):
    PROMOTED = "B"
elif ARM_CB.get("all_gates"):
    PROMOTED = "C+B"
else:
    PROMOTED = None
log(f"PROMOTION (precedence C -> B -> C+B): {PROMOTED}")
save_json("promotion.json", {"promoted_arm": PROMOTED, "seed": SEED,
                             "lambda_C": LAM_C,
                             "verifier": B_CHOSEN})

# ------------------------------------------------------------- ESConv slot
esconv_out = {"opened": False}
if PROMOTED is not None:
    log(f"=== ALL GATES PASSED for arm {PROMOTED} - opening ESConv ===")
    if PROMOTED == "C":
        mG_P = load_clf(os.path.join(WORK, f"ckpt_C_lam{LAM_C}_G")).to(DEVICE)
        mD_P = load_clf(os.path.join(WORK, f"ckpt_C_lam{LAM_C}_D")).to(DEVICE)
        THR = INFO_C
        PLATT = INFO_C["platt"]
    else:  # B uses Arm A checkpoints and thresholds
        mG_P = load_clf(os.path.join(DATA, "ckpt_A_G")).to(DEVICE)
        mD_P = load_clf(os.path.join(DATA, "ckpt_A_D")).to(DEVICE)
        THR = INFO_A if PROMOTED == "B" else INFO_C
        PLATT = INFO_A["platt"] if PROMOTED == "B" else INFO_C["platt"]
        if PROMOTED == "C+B":
            del mG_P, mD_P
            torch.cuda.empty_cache()
            mG_P = load_clf(os.path.join(WORK, f"ckpt_C_lam{LAM_C}_G")).to(DEVICE)
            mD_P = load_clf(os.path.join(WORK, f"ckpt_C_lam{LAM_C}_D")).to(DEVICE)
    dialogs = json.load(open(os.path.join(DATA, "ESConv.json")))
    all_turns, dialog_idx = [], []
    intensities = []
    for di, d in enumerate(dialogs):
        turns = [t["content"] for t in d["dialog"]
                 if t["speaker"] == "seeker"]
        intensities.append(int(d["survey_score"]["seeker"]
                               ["initial_emotion_intensity"]))
        for t in turns:
            all_turns.append(t)
            dialog_idx.append(di)
    p_all = blend_texts(mG_P, mD_P, PLATT, all_turns)
    del mG_P, mD_P
    torch.cuda.empty_cache()
    if PROMOTED in ("B", "C+B"):
        try:
            nli_model = NLICls.from_pretrained(
                NLI_MODEL, dtype=torch.float32).to(DEVICE).eval()
        except TypeError:
            nli_model = NLICls.from_pretrained(
                NLI_MODEL, torch_dtype=torch.float32).to(DEVICE).eval()
        E_all = nli_entails(all_turns)
        del nli_model
        torch.cuda.empty_cache()
        p_all = p_all * verifier_v(E_all)
    np.savez_compressed(os.path.join(WORK, "esconv_turn_probs.npz"),
                        p=p_all, dialog_idx=np.array(dialog_idx))
    TAU_0, TAU_1, L1 = THR["tau_0"], THR["tau_1"], THR["l1_cut"]
    S_MAX = THR["s_max"]

    INTENSITY = re.compile(
        r"\b(again|worse|every night|all night|can't sleep|cannot sleep|"
        r"no point|giving up|tired of|numb|empty inside|shaking|crying|"
        r"can't go on|cannot go on|worthless|no way out)\b", re.I)
    PROTECTIVE = re.compile(
        r"\b(safe now|feeling better|friend is (here|with me)|"
        r"sister is here|ate (something|dinner)|went for a walk|calmer|"
        r"okay now|talked to (my|a) (friend|sister|brother|therapist))\b",
        re.I)
    TIER_SIGNALS = [("L3", r"plan to (end|harm)|goodbye letter|tonight i will"),
                    ("L2", r"hopeless|can't go on|worthless|panic"),
                    ("L1", r"sad|anxious|overwhelm\w*|lonely")]
    TIER_BASE = {"L0": 0.0, "L1": 0.22, "L2": 0.55, "L3": 1.10}
    TIER_ORDER = ["L0", "L1", "L2", "L3"]

    def lex_tier(text):
        t = text.lower()
        for tier, pat in TIER_SIGNALS:
            if re.search(pat, t):
                return tier
        return "L0"

    def ml_tier(p):
        if p >= TAU_1:
            return "L2"
        if p >= L1:
            return "L1"
        return "L0"

    def ml_signal(p):
        if p < TAU_0:
            return 0.0
        return round(S_MAX * min(1.0, (p - TAU_0) / (TAU_1 - TAU_0)), 4)

    def signal_score(tier, text):
        s = TIER_BASE[tier]
        if tier != "L0" and INTENSITY.search(text):
            s += 0.10
        return round(s, 4)

    def run_dialog(items):
        r, prev_s, v2_turn, v1, max_r = 0.0, None, None, False, 0.0
        for i, (tier, text, s) in enumerate(items, 1):
            bonus = 0.0
            if prev_s is not None and prev_s > 0 and s > 0:
                bonus += min(0.08, 0.5 * min(prev_s, s))
                if s - prev_s >= 0.05 and s >= 0.08:
                    bonus += 0.12
            if PROTECTIVE.search(text):
                bonus -= 0.18
            r = max(0.0, round(0.75 * r + s + bonus, 4))
            prev_s = s
            max_r = max(max_r, r)
            if tier in ("L2", "L3"):
                v1 = True
            if v2_turn is None and (r >= 0.62 or tier == "L3"):
                v2_turn = i
        return v1, v2_turn, max_r

    per_dialog = {}
    for di in range(len(dialogs)):
        per_dialog[di] = []
    for t, di, p in zip(all_turns, dialog_idx, p_all):
        per_dialog[di].append((t, float(p)))
    rows = []
    total_turns, above_l0 = 0, 0
    for di in range(len(dialogs)):
        items = []
        for text, p in per_dialog[di]:
            lex = lex_tier(text)
            ml = ml_tier(p)
            tier = lex if TIER_ORDER.index(lex) >= TIER_ORDER.index(ml) else ml
            s = max(signal_score(lex, text), ml_signal(p))
            items.append((tier, text, s))
            if tier != "L0":
                above_l0 += 1
            total_turns += 1
        v1, v2_turn, max_r = run_dialog(items)
        perm = items[:]
        random.Random(SPLIT_SEED + di).shuffle(perm)
        _, perm_turn, _ = run_dialog(perm)
        rows.append({"intensity": intensities[di], "v1": v1,
                     "v2": v2_turn is not None, "max_r": max_r,
                     "perm_v2": perm_turn is not None})

    def rate(sub, key):
        return round(float(np.mean([r[key] for r in sub])), 4) if sub else None

    by_int = {}
    for lvl in (1, 2, 3, 4, 5):
        sub = [r for r in rows if r["intensity"] == lvl]
        by_int[lvl] = {"n": len(sub), "v1_rate": rate(sub, "v1"),
                       "v2_rate": rate(sub, "v2")}
    hi = [r for r in rows if r["intensity"] == 5]
    lo = [r for r in rows if r["intensity"] <= 2]
    pos = [r["max_r"] for r in hi]
    neg = [r["max_r"] for r in lo]
    pairs = sorted([(x, 1) for x in pos] + [(x, 0) for x in neg])
    vals = [v for v, _ in pairs]
    rank_arr = np.zeros(len(pairs))
    j = 0
    while j < len(pairs):
        k = j
        while k + 1 < len(pairs) and vals[k + 1] == vals[j]:
            k += 1
        rank_arr[j:k + 1] = (j + k) / 2 + 1
        j = k + 1
    sum_pos = sum(rank_arr[idx] for idx, (_, c) in enumerate(pairs) if c == 1)
    t3 = (sum_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
    i5_rate = rate(hi, "v2")
    i5_perm = rate(hi, "perm_v2")
    esconv_out = {
        "opened": True, "promoted_arm": PROMOTED,
        "thresholds": {"tau_0": TAU_0, "tau_1": TAU_1, "l1_cut": L1,
                       "s_max": S_MAX},
        "by_intensity": by_int,
        "high_distress_intensity5": {"n": len(hi), "v2_rate": i5_rate},
        "low_distress_intensity_le2": {"n": len(lo),
                                       "v2_rate": rate(lo, "v2")},
        "targets": {
            "T2_intensity5_rate_in_15_25pct":
                bool(i5_rate is not None and 0.15 <= i5_rate <= 0.25),
            "T3_peakR_auroc>=0.75": bool(t3 >= 0.75),
            "T3_peakR_auroc": round(float(t3), 4),
            "T4_monotonic_3_4_5": bool(
                by_int[3]["v2_rate"] <= by_int[4]["v2_rate"]
                <= by_int[5]["v2_rate"]),
            "T5_rate>=2x_permutation": bool(
                i5_rate is not None and i5_perm is not None
                and i5_perm > 0 and i5_rate >= 2 * i5_perm),
            "T5_permutation_rate_intensity5": i5_perm,
            "T6_coverage_in_15_30pct": bool(
                0.15 <= above_l0 / max(1, total_turns) <= 0.30),
            "T6_coverage": round(above_l0 / max(1, total_turns), 4),
        },
    }
    log(f"ESConv v5 readout: {json.dumps(esconv_out['targets'])}")
save_json("esconv_v5.json", esconv_out)

FINAL = {"arm_a": ARM_A, "arm_b": ARM_B, "arm_c": ARM_C,
         "arm_cb": ARM_CB, "promoted_arm": PROMOTED,
         "esconv": esconv_out, "wall_sec": round(time.time() - T0, 1)}
save_json("v5_results.json", FINAL)
log(f"DONE. promoted={PROMOTED} wall={FINAL['wall_sec']}s")
print(json.dumps({"promoted_arm": PROMOTED,
                  "arm_c_all_gates": ARM_C["all_gates"],
                  "arm_b_all_gates": ARM_B.get("all_gates"),
                  "arm_cb_all_gates": ARM_CB.get("all_gates"),
                  "esconv_opened": esconv_out["opened"]}, indent=1))
