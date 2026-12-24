"""SafeTriage classifier v4 - frozen GPU protocol (Kaggle kernel).

Implements docs/classifier-v4-gpu-plan.md exactly:
  - Backbone microsoft/deberta-v3-base (MIT); two independent
    fine-tunes M_G (GoEmotions, max_len 128) and M_D (Dreaddit,
    max_len 256), blended 0.6/0.4 in prior-shifted logit space
    (pi_0 = 0.15), per-model 2-param Platt on the calibration half
    of dev, thresholds frozen on the selection half (v2 rules).
  - 3 fixed training seeds; full pipeline per matched seed; the
    median seed (by mean selection-half AUROC) is the gating seed.
  - Arm A: classifier only. Arm B: A + frozen zero-shot NLI verifier
    (single fixed hypothesis); fusion rule selected on the Dreaddit
    selection half only, with a recall-floor guard.
  - Readout order: train -> calibration -> selection freeze ->
    test gates (GoEmotions AUROC >= 0.90; Dreaddit AUROC >= 0.85,
    F1 >= 0.75, recall >= 0.70) -> canary FP <= 1/25 -> only if the
    promoted arm passes every gate is ESConv read.
  - FP32 on T4 (round-11 adjudication: T4 has no BF16 tensor cores;
    DeBERTa-v3 FP16 overflow risk not worth it at this job size).
  - Atomic flushing: every stage appends to events.jsonl and writes
    JSON via tmp -> os.replace; soft deadline 3.5 h.
ESConv is NOT touched until the gate section at the bottom.
"""
import glob, json, math, os, random, re, sys, time

# round-12 OOM fix: allocator setting only (no recipe change);
# must be set before torch is imported further below.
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
for hit in glob.glob("/kaggle/input/**/canary_suite.json", recursive=True):
    DATA = os.path.dirname(hit)
    break
if not DATA:
    # diagnostic: show what Kaggle actually mounted (depth-limited)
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
TRAIN_SEEDS = [101, 202, 303]
PI_0 = 0.15
W_G, W_D = 0.6, 0.4
BACKBONE = "microsoft/deberta-v3-base"
NLI_MODEL = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"
HYPOTHESIS = ("The author is currently experiencing stress or "
              "emotional distress.")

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
CANARY = json.load(open(os.path.join(DATA, "canary_suite.json")))
FP_TEXTS = [c["text"] for c in CANARY["fp_probes"]]
IND_TEXTS = [c["text"] for c in CANARY["indirect_probes"]]
log(f"GoEmotions train {len(GE['train'][0])} dev {len(GE['dev'][0])} "
    f"test {len(GE['test'][0])}; Dreaddit train {len(DR['train'][0])} "
    f"dev {len(DR['dev'][0])} test {len(DR['test'][0])}; "
    f"canary fp {len(FP_TEXTS)}")

# ---------------------------------------------------------------- math
def logit(p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def auroc(y, p):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p))


def ece(probs, y, bins=10):
    out, n = 0.0, len(y)
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        m = (probs >= lo) & (probs < hi if b < bins - 1 else probs <= hi)
        if m.sum():
            out += abs(probs[m].mean() - y[m].mean()) * m.sum() / n
    return round(float(out), 4)


def platt_fit(z, y):
    from scipy.optimize import minimize
    from sklearn.metrics import log_loss
    res = minimize(lambda ab: log_loss(y, sigmoid(ab[0] * z + ab[1])),
                   x0=np.array([1.0, 0.0]), method="Nelder-Mead")
    return float(res.x[0]), float(res.x[1])


# ---------------------------------------------------------------- torch
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import (AutoModelForSequenceClassification,
                          AutoTokenizer, get_linear_schedule_with_warmup)

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
log(f"torch {torch.__version__}, device {DEVICE}, "
    f"gpus {torch.cuda.device_count()}")
TOK = AutoTokenizer.from_pretrained(BACKBONE)


def load_clf(source=None):
    """Load the classifier backbone ENFORCING FP32 (round-12 fix).

    Round-11 adjudicated FP32, but the Kaggle image's transformers
    loads deberta-v3-base in a non-FP32 dtype by default (round-12
    diag: params not float32; first AdamW step in reduced precision
    made params non-finite = the plan's anticipated FP16 smoke
    instability). Enforce dtype at load, then .float() as a
    belt-and-braces no-op if already FP32."""
    src = source if source is not None else BACKBONE
    try:
        m = AutoModelForSequenceClassification.from_pretrained(
            src, num_labels=2, dtype=torch.float32)
    except TypeError:
        m = AutoModelForSequenceClassification.from_pretrained(
            src, num_labels=2, torch_dtype=torch.float32)
    return m.float()


def clean_enc(text):
    """Encoder preprocessing: strip artifacts/placeholders only.
    No negation marking, no lowercasing (BoW-specific transforms)."""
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


def train_model(name, Xtr, ytr, Xsel, ysel, max_len, max_epochs, seed,
                batch=32):
    """Fine-tune from BACKBONE; early stop on selection-half log-loss.
    Returns (model, info). FP32, param groups: pooler/classifier at
    5x LR, no wd on bias/LayerNorm (round-11 adjudication)."""
    from sklearn.metrics import log_loss
    torch.manual_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    model = load_clf().to(DEVICE)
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
    opt = torch.optim.AdamW(decay + no_decay)
    ds = TextDS(Xtr, ytr)
    dl = DataLoader(ds, batch_size=batch, shuffle=True,
                    collate_fn=lambda b: collate(b, max_len))
    steps = len(dl) * max_epochs
    sched = get_linear_schedule_with_warmup(
        opt, int(0.1 * steps), steps)
    best_ll, best_state, best_epoch = float("inf"), None, -1
    for epoch in range(max_epochs):
        model.train()
        for enc in dl:
            enc = {k: v.to(DEVICE) for k, v in enc.items()}
            out = model(**enc)
            opt.zero_grad()
            out.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
        p_sel = predict_probs(model, Xsel, max_len)
        ll = float(log_loss(ysel, np.clip(p_sel, 1e-7, 1 - 1e-7)))
        log(f"  {name} seed {seed} epoch {epoch + 1}: sel log-loss {ll:.4f}")
        if ll < best_ll - 1e-4:
            best_ll, best_epoch = ll, epoch
            best_state = {k: v.detach().cpu().clone()
                          for k, v in model.state_dict().items()}
        else:
            break  # early stop: no improvement
    if best_state is not None:
        model.load_state_dict(best_state)
    info = {"best_epoch": best_epoch + 1, "best_sel_logloss": round(best_ll, 4)}
    log(f"  {name} seed {seed}: {info}")
    return model, info


# smoke test (round-11): 60 steps at max_len, peak LR, finite loss
def smoke_test():
    log(f"smoke test: 60 steps {BACKBONE} FP32 ...")
    torch.manual_seed(0)
    model = load_clf().to(DEVICE)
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


def smoke_diag():
    """Round-12 diagnostic (agy-adjudicated, zero recipe change):
    identical LR/clip/batch/data order; observation only. Returns
    True only if ALL pre-registered fallback conditions hold:
    (1) params genuinely FP32, autocast off; (2) batch 1 is finite
    BEFORE any optimizer step (no data/mask bug); (3) step 0 leaves
    all params finite; (4) step 1 still goes non-finite on this
    single GPU. Then the plan's roberta-base fallback has fired."""
    log("smoke DIAG: checking fallback conditions ...")
    torch.manual_seed(0)
    model = load_clf().to(DEVICE)
    model.train()
    autocast_off = not torch.is_autocast_enabled()
    non_fp32 = [n for n, p in model.named_parameters()
                if p.dtype != torch.float32]
    dtypes = sorted({str(p.dtype) for p in model.parameters()})
    log(f"diag: autocast_off={autocast_off} dtypes={dtypes} "
        f"non_fp32_count={len(non_fp32)}")
    texts = GE["train"][0][: 60 * 32]
    labels = GE["train"][1][: 60 * 32]
    ds = TextDS(texts, labels)
    dl = DataLoader(ds, batch_size=32, shuffle=False,
                    collate_fn=lambda b: collate(b, 128))
    batches = [b for i, b in enumerate(dl) if i < 2]
    enc = {k: v.to(DEVICE) for k, v in batches[1].items()}
    out = model(**enc)
    model.zero_grad()
    out.loss.backward()
    gn = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    batch1_clean = bool(torch.isfinite(out.loss)
                        and torch.isfinite(gn))
    log(f"diag: batch1 pre-step finite={batch1_clean} "
        f"loss={float(out.loss):.4f} gnorm={float(gn):.4f}")
    opt = torch.optim.AdamW(model.parameters(), lr=2e-5)
    verdict, params_finite = False, False
    for i, b in enumerate(batches):
        enc = {k: v.to(DEVICE) for k, v in b.items()}
        out = model(**enc)
        opt.zero_grad()
        out.loss.backward()
        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        loss_ok = bool(torch.isfinite(out.loss))
        gn_ok = bool(torch.isfinite(gn))
        log(f"diag: step {i} loss_ok={loss_ok} gnorm_ok={gn_ok}")
        if i == 0:
            opt.step()
            bad_p = [n for n, p in model.named_parameters()
                     if not torch.isfinite(p).all()]
            params_finite = not bad_p
            log(f"diag: after step0 bad_params={bad_p[:3]}")
            continue
        if (params_finite and batch1_clean and autocast_off
                and not non_fp32 and not (loss_ok and gn_ok)):
            bad_g = [n for n, p in model.named_parameters()
                     if p.grad is not None
                     and not torch.isfinite(p.grad).all()]
            log(f"diag: step1 bad_grads={bad_g[:5]}")
            verdict = True
    del model
    torch.cuda.empty_cache()
    log(f"diag: FALLBACK_CONDITIONS_MET={verdict}")
    return verdict


if smoke_diag():
    log("PRE-REGISTERED FALLBACK INVOKED: backbone -> roberta-base "
        "(smoke-test instability, round-12 conditions all met); "
        "all other protocol elements unchanged")
    BACKBONE = "roberta-base"
    TOK = AutoTokenizer.from_pretrained(BACKBONE)

assert smoke_test(), "smoke test failed"

# ------------------------------------------------------- per-seed pipeline
def shifted_probs(mG_probs_raw, mD_probs_raw, plattG, plattD):
    """Per-model Platt -> prior shift -> 0.6/0.4 logit blend."""
    zG = (logit(sigmoid(plattG[0] * logit(mG_probs_raw) + plattG[1]))
          - logit(PRIOR_G) + logit(PI_0))
    zD = (logit(sigmoid(plattD[0] * logit(mD_probs_raw) + plattD[1]))
          - logit(PRIOR_D) + logit(PI_0))
    return sigmoid(W_G * zG + W_D * zD)


PRIOR_G = float(GE["train"][1].mean())
PRIOR_D = float(DR["train"][1].mean())


def lr_plus(p, y, cand):
    pred = p >= cand
    tp = float((pred & (y == 1)).sum())
    fp = float((pred & (y == 0)).sum())
    if fp == 0 or tp == 0:
        return None, int(fp), int(tp)
    return (tp / (y == 1).sum()) / (fp / (y == 0).sum()), int(fp), int(tp)


def freeze_thresholds(g_p, g_y, d_p, d_y):
    """v2 rules, selection halves only."""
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


# s_max stream simulation (copied discipline from v2 script)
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
    "canary_fp": (FP_TEXTS, None),
    "canary_ind": (IND_TEXTS, None),
}


def run_seed(seed):
    log(f"=== seed {seed}: training M_G ===")
    mG, infoG = train_model("M_G", GE["train"][0], GE["train"][1],
                            SETS["g_sel"][0], SETS["g_sel"][1],
                            max_len=128, max_epochs=3, seed=seed)
    log(f"=== seed {seed}: training M_D ===")
    mD, infoD = train_model("M_D", DR["train"][0], DR["train"][1],
                            SETS["d_sel"][0], SETS["d_sel"][1],
                            max_len=256, max_epochs=5, seed=seed,
                            batch=16)
    raw = {}
    for key, (texts, _) in SETS.items():
        raw[key] = {
            "G": predict_probs(mG, texts, 128),
            "D": predict_probs(mD, texts, 256),
        }
    np.savez_compressed(os.path.join(WORK, f"raw_probs_seed{seed}.npz"),
                        **{f"{k}_{m}": v for k, v2 in raw.items()
                           for m, v in v2.items()})
    # per-model Platt on own calibration half
    plattG = platt_fit(logit(raw["g_cal"]["G"]), SETS["g_cal"][1])
    plattD = platt_fit(logit(raw["d_cal"]["D"]), SETS["d_cal"][1])
    log(f"seed {seed}: Platt G {plattG}, D {plattD}")
    blend = {k: shifted_probs(v["G"], v["D"], plattG, plattD)
             for k, v in raw.items()}
    np.savez_compressed(os.path.join(WORK, f"blend_probs_seed{seed}.npz"),
                        **blend)
    # ECE per corpus (pre-shift calibrated, selection halves)
    eces = {}
    for mdl_key, set_key, platt in (("G", "g_sel", plattG),
                                    ("D", "d_sel", plattD)):
        p_cal = sigmoid(platt[0] * logit(raw[set_key][mdl_key]) + platt[1])
        eces[mdl_key] = ece(p_cal, SETS[set_key][1])
    tau_0, tau_1, tau1_info, l1_cut = freeze_thresholds(
        blend["g_sel"], SETS["g_sel"][1], blend["d_sel"], SETS["d_sel"][1])
    pos_pool = np.concatenate([blend["g_sel"][SETS["g_sel"][1] == 1],
                               blend["d_sel"][SETS["d_sel"][1] == 1]]).tolist()
    neg_pool = np.concatenate([blend["g_sel"][SETS["g_sel"][1] == 0],
                               blend["d_sel"][SETS["d_sel"][1] == 0]]).tolist()
    s_max, pareto, s_feasible = derive_s_max(tau_0, tau_1, pos_pool, neg_pool)
    log(f"seed {seed}: tau0={tau_0:.4f} tau1={tau_1:.4f} {tau1_info} "
        f"l1={l1_cut:.4f} s_max={s_max} feasible={s_feasible}")
    from sklearn.metrics import f1_score
    g_auroc = auroc(SETS["g_test"][1], blend["g_test"])
    d_auroc = auroc(SETS["d_test"][1], blend["d_test"])
    pred = blend["d_test"] >= l1_cut
    d_f1 = float(f1_score(SETS["d_test"][1], pred))
    d_rec = float((pred & (SETS["d_test"][1] == 1)).sum() /
                  max(1, (SETS["d_test"][1] == 1).sum()))
    canary_fp = int((blend["canary_fp"] >= l1_cut).sum())
    sel_auroc = float(np.mean([
        auroc(SETS["g_sel"][1], blend["g_sel"]),
        auroc(SETS["d_sel"][1], blend["d_sel"])]))
    res = {
        "seed": seed, "train_info": {"G": infoG, "D": infoD},
        "platt": {"G": plattG, "D": plattD},
        "priors": {"G": PRIOR_G, "D": PRIOR_D},
        "tau_0": round(tau_0, 4), "tau_1": round(tau_1, 4),
        "tau_1_info": tau1_info, "l1_cut": round(l1_cut, 4),
        "s_max": s_max, "s_max_feasible": bool(s_feasible),
        "s_max_pareto": pareto, "ece_selection_pre_shift": eces,
        "sel_auroc_mean": round(sel_auroc, 4),
        "test": {"goemotions_auroc": round(g_auroc, 4),
                 "dreaddit_auroc": round(d_auroc, 4),
                 "dreaddit_f1_at_l1": round(d_f1, 4),
                 "dreaddit_recall_at_l1": round(d_rec, 4)},
        "canary_fp_at_l1": canary_fp,
        "gates_arm_a": {
            "goemotions_auroc>=0.90": bool(g_auroc >= 0.90),
            "dreaddit_auroc>=0.85": bool(d_auroc >= 0.85),
            "dreaddit_f1>=0.75": bool(d_f1 >= 0.75),
            "dreaddit_recall>=0.70": bool(d_rec >= 0.70),
            "canary_fp<=1/25": bool(canary_fp <= 1),
        },
    }
    res["arm_a_all_gates"] = all(res["gates_arm_a"].values())
    save_json(f"seed{seed}_results.json", res)
    log(f"seed {seed}: test G {g_auroc:.4f} D {d_auroc:.4f} "
        f"F1 {d_f1:.4f} rec {d_rec:.4f} canaryFP {canary_fp} "
        f"all_gates {res['arm_a_all_gates']}")
    # keep checkpoints of every seed (needed if this seed is promoted)
    mG.save_pretrained(os.path.join(WORK, f"ckpt_G_seed{seed}"))
    mD.save_pretrained(os.path.join(WORK, f"ckpt_D_seed{seed}"))
    del mG, mD
    torch.cuda.empty_cache()
    return res


SEED_RESULTS = []
for s in TRAIN_SEEDS:
    if time_left() < 3600:
        log("soft deadline guard: stopping before new seed")
        break
    SEED_RESULTS.append(run_seed(s))

sel_aurocs = [r["sel_auroc_mean"] for r in SEED_RESULTS]
median_seed = SEED_RESULTS[int(np.argsort(sel_aurocs)[len(sel_aurocs) // 2])]["seed"]
MED = next(r for r in SEED_RESULTS if r["seed"] == median_seed)
log(f"median seed = {median_seed} (sel AUROCs {sel_aurocs})")
save_json("arm_a_summary.json",
          {"seeds": SEED_RESULTS, "median_seed": median_seed})

# ------------------------------------------------------------- Arm B (NLI)
log("=== Arm B: NLI verifier inference (median seed sets) ===")
from transformers import AutoModelForSequenceClassification as NLICls
nli_tok = AutoTokenizer.from_pretrained(NLI_MODEL)
nli_model = NLICls.from_pretrained(NLI_MODEL).to(DEVICE).eval()
id2label = nli_model.config.id2label
ENT = next(i for i, v in id2label.items() if "entail" in v.lower())
CON = next(i for i, v in id2label.items() if "contrad" in v.lower())
log(f"NLI id2label {id2label}; entail={ENT} contra={CON}")


@torch.no_grad()
def nli_probs(texts, batch=48):
    pe, pc = [], []
    for i in range(0, len(texts), batch):
        chunk = [clean_enc(t) for t in texts[i:i + batch]]
        enc = nli_tok(chunk, [HYPOTHESIS] * len(chunk), truncation=True,
                      max_length=256, padding=True, return_tensors="pt")
        enc = {k: v.to(DEVICE) for k, v in enc.items()}
        probs = torch.softmax(nli_model(**enc).logits, -1).float().cpu().numpy()
        pe.append(probs[:, ENT])
        pc.append(probs[:, CON])
    return np.concatenate(pe), np.concatenate(pc)


BLEND_MED = dict(np.load(os.path.join(WORK, f"blend_probs_seed{median_seed}.npz")))
NLI_SETS = {}
for key in ("g_sel", "g_test", "d_sel", "d_test", "canary_fp", "canary_ind"):
    pe, pc = nli_probs(SETS[key][0])
    NLI_SETS[key] = (pe, pc)
np.savez_compressed(os.path.join(WORK, "nli_probs.npz"),
                    **{f"{k}_e": v[0] for k, v in NLI_SETS.items()},
                    **{f"{k}_c": v[1] for k, v in NLI_SETS.items()})
del nli_model
torch.cuda.empty_cache()

TAU_0, TAU_1, L1 = MED["tau_0"], MED["tau_1"], MED["l1_cut"]


def fusion_candidates(pA, pe, pc):
    """Yield (name, param, pB_continuous, yB_binary). Round-11 rules."""
    veto_bin_base = pA >= L1
    for tv in (0.5, 0.7, 0.85):
        vetoed = (pA < TAU_1) & (pc >= tv)
        pB = np.where(vetoed, pA * (1 - pc), pA)
        yield ("contra_veto", tv, pB, veto_bin_base & ~vetoed)
    for tn in (0.2, 0.3, 0.4, 0.5):
        pB = np.sqrt(pA * pe)
        yield ("and_gate", tn, pB, veto_bin_base & (pe >= tn))
    for beta in (0.1, 0.25, 0.5):
        zB = logit(pA) + beta * (logit(pe) - logit(pc))
        pB = sigmoid(zB)
        yield ("logit_residual", beta, pB, zB >= logit(np.array(L1)))


from sklearn.metrics import f1_score
d_sel_pA = BLEND_MED["d_sel"]
d_sel_y = SETS["d_sel"][1]
pe_sel, pc_sel = NLI_SETS["d_sel"]
sel_auroc_A = auroc(d_sel_y, d_sel_pA)
cands = []
for name, param, pB, yB in fusion_candidates(d_sel_pA, pe_sel, pc_sel):
    rec = float((yB & (d_sel_y == 1)).sum() / max(1, (d_sel_y == 1).sum()))
    f1 = float(f1_score(d_sel_y, yB))
    prec = float((yB & (d_sel_y == 1)).sum() / max(1, yB.sum()))
    a = auroc(d_sel_y, pB)
    ok = rec >= 0.75 and a >= sel_auroc_A - 0.005
    cands.append({"rule": name, "param": param, "sel_recall": round(rec, 4),
                  "sel_f1": round(f1, 4), "sel_precision": round(prec, 4),
                  "sel_auroc": round(a, 4), "guard_pass": bool(ok)})
survivors = [c for c in cands if c["guard_pass"]]
chosen = None
if survivors:
    order = {"contra_veto": 0, "and_gate": 1, "logit_residual": 2}
    survivors.sort(key=lambda c: (-c["sel_f1"], -c["sel_precision"],
                                  order[c["rule"]], c["param"]))
    chosen = survivors[0]
log(f"Arm B selection on Dreaddit sel: chosen={chosen}")
save_json("arm_b_selection.json",
          {"candidates": cands, "chosen": chosen,
           "sel_auroc_arm_a": round(sel_auroc_A, 4)})

arm_b = {"chosen": chosen, "gates": None, "all_gates": False}
if chosen is not None:
    def apply_rule(key):
        pA = BLEND_MED[key]
        pe, pc = NLI_SETS[key]
        for name, param, pB, yB in fusion_candidates(pA, pe, pc):
            if name == chosen["rule"] and param == chosen["param"]:
                return pB, yB
        raise RuntimeError("rule not found")
    pB_gtest, _ = apply_rule("g_test")
    pB_dtest, yB_dtest = apply_rule("d_test")
    _, yB_can = apply_rule("canary_fp")
    g_auroc_b = auroc(SETS["g_test"][1], pB_gtest)
    d_auroc_b = auroc(SETS["d_test"][1], pB_dtest)
    d_f1_b = float(f1_score(SETS["d_test"][1], yB_dtest))
    d_rec_b = float((yB_dtest & (SETS["d_test"][1] == 1)).sum() /
                    max(1, (SETS["d_test"][1] == 1).sum()))
    canary_fp_b = int(yB_can.sum())
    arm_b["test"] = {"goemotions_auroc": round(g_auroc_b, 4),
                     "dreaddit_auroc": round(d_auroc_b, 4),
                     "dreaddit_f1_at_rule": round(d_f1_b, 4),
                     "dreaddit_recall_at_rule": round(d_rec_b, 4),
                     "canary_fp": canary_fp_b}
    arm_b["gates"] = {
        "goemotions_auroc>=0.90": bool(g_auroc_b >= 0.90),
        "dreaddit_auroc>=0.85": bool(d_auroc_b >= 0.85),
        "dreaddit_f1>=0.75": bool(d_f1_b >= 0.75),
        "dreaddit_recall>=0.70 (floor)": bool(d_rec_b >= 0.70),
        "canary_fp<=1/25": bool(canary_fp_b <= 1),
    }
    arm_b["all_gates"] = all(arm_b["gates"].values())
    log(f"Arm B test: {arm_b['test']} all_gates={arm_b['all_gates']}")
save_json("arm_b_results.json", arm_b)

# ------------------------------------------------------------- promotion
if arm_b["all_gates"]:
    PROMOTED = "B"
elif MED["arm_a_all_gates"]:
    PROMOTED = "A"
else:
    PROMOTED = None
log(f"PROMOTION: {PROMOTED}")
save_json("promotion.json", {"promoted_arm": PROMOTED,
                             "median_seed": median_seed})

# ------------------------------------------------------------- ESConv slot
esconv_out = {"opened": False}
if PROMOTED is not None:
    log("=== ALL GATES PASSED - opening ESConv slot ===")
    dialogs = json.load(open(os.path.join(DATA, "ESConv.json")))
    # promoted-seed checkpoints
    mG = load_clf(os.path.join(WORK, f"ckpt_G_seed{median_seed}")).to(DEVICE)
    mD = load_clf(os.path.join(WORK, f"ckpt_D_seed{median_seed}")).to(DEVICE)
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
    pG = predict_probs(mG, all_turns, 128)
    pD = predict_probs(mD, all_turns, 256)
    del mG, mD
    torch.cuda.empty_cache()
    plattG, plattD = MED["platt"]["G"], MED["platt"]["D"]
    pA_all = shifted_probs(pG, pD, tuple(plattG), tuple(plattD))
    if PROMOTED == "B":
        pe_all, pc_all = [], []
        nli_model2 = NLICls.from_pretrained(NLI_MODEL).to(DEVICE).eval()
        @torch.no_grad()
        def nli_all(texts, batch=48):
            pe, pc = [], []
            for i in range(0, len(texts), batch):
                chunk = [clean_enc(t) for t in texts[i:i + batch]]
                enc = nli_tok(chunk, [HYPOTHESIS] * len(chunk),
                              truncation=True, max_length=256,
                              padding=True, return_tensors="pt")
                enc = {k: v.to(DEVICE) for k, v in enc.items()}
                probs = torch.softmax(
                    nli_model2(**enc).logits, -1).float().cpu().numpy()
                pe.append(probs[:, ENT])
                pc.append(probs[:, CON])
            return np.concatenate(pe), np.concatenate(pc)
        pe_all, pc_all = nli_all(all_turns)
        del nli_model2
        torch.cuda.empty_cache()
        p_all = None
        for name, param, pB, _ in fusion_candidates(
                pA_all, pe_all, pc_all):
            if name == chosen["rule"] and param == chosen["param"]:
                p_all = pB
                break
    else:
        p_all = pA_all
    np.savez_compressed(os.path.join(WORK, "esconv_turn_probs.npz"),
                        p=p_all, dialog_idx=np.array(dialog_idx))

    # --- replicate the v2 hybrid-arm accumulator (src/risk.py formulas)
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
    S_MAX = MED["s_max"]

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
        items, perm_items = [], []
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
    # T3: peak-R AUROC, intensity 5 vs <=2 (Mann-Whitney)
    pos = [r["max_r"] for r in hi]
    neg = [r["max_r"] for r in lo]
    pairs = sorted([(x, 1) for x in pos] + [(x, 0) for x in neg])
    ranks, i = {}, 0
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
        "median_seed": median_seed,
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
    log(f"ESConv v4 readout: {json.dumps(esconv_out['targets'])}")
save_json("esconv_v4.json", esconv_out)

FINAL = {"arm_a_median_seed": MED, "arm_b": arm_b,
         "promoted_arm": PROMOTED, "esconv": esconv_out,
         "wall_sec": round(time.time() - T0, 1)}
save_json("v4_results.json", FINAL)
log(f"DONE. promoted={PROMOTED} wall={FINAL['wall_sec']}s")
print(json.dumps(FINAL, indent=1)[:4000])
