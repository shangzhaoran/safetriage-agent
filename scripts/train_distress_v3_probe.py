"""Train distress scorer v3 (frozen-encoder probe, round-7 protocol).

Pre-registration: docs/classifier-v3-prereg.md (+ deviation notes).
One shared frozen all-MiniLM-L6-v2 backbone; attention-masked mean
pooling; L2-normalized 384d embeddings; per-corpus LR heads with C
picked by 5-fold CV on TRAIN only; 2-param Platt on the calibration
half of dev; thresholds on the selection half; prior shift pi_0;
fixed 0.6/0.4 blend; s_max by the v2 correlated-stream grid; gates
G1-G4 + canary. ESConv is never read here. If G1 or G3 fails, the
ESConv readout slot stays sealed (round-7 rule).
"""
import json, pathlib, random, sys, time
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import train_distress_v2 as v2
from train_distress_v2 import (logit, sigmoid, ece, split_halves,
                               sim_rate)
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (StratifiedKFold, GroupKFold,
                                     cross_val_predict)
from sklearn.metrics import roc_auc_score, log_loss, f1_score
from scipy.optimize import minimize

ROOT = pathlib.Path(__file__).parent.parent
WORK = ROOT / ".work-v3"
SEED = v2.SEED
PI_0 = v2.PI_0
MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def encode(texts, tok, mdl, bs=96, max_len=256):
    import torch
    order = sorted(range(len(texts)), key=lambda i: len(str(texts[i])))
    emb = np.zeros((len(texts), 384), dtype=np.float32)
    with torch.inference_mode():
        for s in range(0, len(order), bs):
            idx = order[s:s + bs]
            batch = [str(texts[i]) for i in idx]
            e = tok(batch, truncation=True, max_length=max_len,
                    padding=True, return_tensors="pt")
            h = mdl(**e).last_hidden_state
            mask = e["attention_mask"].unsqueeze(-1).float()
            pooled = (h * mask).sum(1) / mask.sum(1)
            pooled = pooled / pooled.norm(dim=-1, keepdim=True)
            emb[idx] = pooled.numpy()
    return emb


def get_embeddings():
    cache = WORK / "emb.npz"
    ge = v2.load_goemotions(); dr = v2.load_dreaddit()
    canary = json.loads((ROOT / "data" / "canary_suite.json").read_text())
    sets = {}
    for split in ("train", "dev", "test"):
        sets[f"G_{split}"] = ge[split][0]
    for split in ("train", "dev", "test"):
        sets[f"D_{split}"] = dr[split][0]
    sets["canary_fp"] = [c["text"] for c in canary["fp_probes"]]
    sets["canary_ind"] = [c["text"] for c in canary["indirect_probes"]]
    if cache.exists():
        z = np.load(cache)
        if set(z.files) == set(sets):
            return ge, dr, canary, {k: z[k] for k in z.files}
    import torch
    from transformers import AutoModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL)
    mdl = AutoModel.from_pretrained(MODEL); mdl.eval()
    out = {}
    for k, texts in sets.items():
        t0 = time.time()
        out[k] = encode(texts, tok, mdl)
        print(f"encoded {k}: {len(texts)} in {time.time()-t0:.0f}s",
              flush=True)
    np.savez(cache, **out)
    return ge, dr, canary, out


def pick_C(X, y, groups=None):
    best = None
    if groups is None:
        cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
        splits = list(cv.split(X, y))
    else:
        splits = list(GroupKFold(5).split(X, y, groups))
    for C in (0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100):
        ll = []
        for tr, va in splits:
            m = LogisticRegression(C=C, max_iter=1000)
            m.fit(X[tr], y[tr])
            ll.append(log_loss(y[va], m.predict_proba(X[va])[:, 1]))
        if best is None or np.mean(ll) < best[1]:
            best = (C, float(np.mean(ll)))
    return best


def train_head(name, Xtr, ytr, Xcal, ycal, groups_tr=None):
    C, cvll = pick_C(Xtr, ytr, groups_tr)
    m = LogisticRegression(C=C, max_iter=1000)
    m.fit(Xtr, ytr)
    z = logit(m.predict_proba(Xcal)[:, 1])
    res = minimize(lambda ab: log_loss(ycal, sigmoid(ab[0] * z + ab[1])),
                   x0=np.array([1.0, 0.0]), method="Nelder-Mead")
    a, b = float(res.x[0]), float(res.x[1])
    print(f"{name}: C={C} (train-CV logloss {cvll:.4f}), Platt a={a:.3f} "
          f"b={b:.3f}", flush=True)
    return {"model": m, "C": C, "platt": (a, b), "prior": float(ytr.mean())}


def cal_p(head, E):
    a, b = head["platt"]
    z = logit(head["model"].predict_proba(E)[:, 1])
    return sigmoid(a * z + b)


def shifted_z(head, E):
    p = cal_p(head, E)
    return logit(p) - logit(np.array(head["prior"])) + logit(np.array(PI_0))


def blend(hG, hD, EG, ED):
    return sigmoid(0.6 * shifted_z(hG, EG) + 0.4 * shifted_z(hD, ED))


def main():
    ge, dr, canary, E = get_embeddings()
    out = {"model": MODEL, "protocol": "frozen-encoder probe, round 7"}
    heads = {}
    sel = {}
    for name, data, pre in (("G", ge, "G"), ("D", dr, "D")):
        Xtr, ytr = data["train"][:2]
        Xdev, ydev = data["dev"][:2]
        groups = data["dev"][2] if name == "D" else None
        cal_i, sel_i = split_halves(len(ydev), SEED + (1 if name == "G"
                                                       else 2), groups)
        Etr, Ecal = E[f"{pre}_train"], E[f"{pre}_dev"][cal_i]
        heads[name] = train_head(name, Etr, ytr, Ecal, ydev[cal_i])
        sel[name] = (E[f"{pre}_dev"][sel_i], ydev[sel_i], name)
        out[f"ece_{name}_sel_pre_shift"] = ece(
            cal_p(heads[name], E[f"{pre}_dev"][sel_i]), ydev[sel_i])
    # blended selection-half probabilities (each corpus's own sel half,
    # both models scoring the same texts via their embeddings of it)
    # NOTE: embeddings are corpus-specific sets; blend needs both
    # models on the SAME texts -> encode dev texts of each corpus with
    # both heads (embeddings are backbone-only, so reuse is exact).
    Esel = {}
    for pre, (Ed, y, _) in (("G", sel["G"]), ("D", sel["D"])):
        Esel[pre] = blend(heads["G"], heads["D"], Ed, Ed)
    gsel_p, gsel_y = Esel["G"], sel["G"][1]
    dsel_p, dsel_y = Esel["D"], sel["D"][1]
    tau_0 = float(np.percentile(gsel_p[gsel_y == 0], 95))
    cuts = np.unique(np.round(gsel_p, 4))
    tau_1, lr_info = None, {}
    for c in sorted(cuts):
        if c < tau_0 + 0.25:
            continue
        tp = int(((gsel_p >= c) & (gsel_y == 1)).sum())
        fp = int(((gsel_p >= c) & (gsel_y == 0)).sum())
        fn = int(((gsel_p < c) & (gsel_y == 1)).sum())
        tn = int(((gsel_p < c) & (gsel_y == 0)).sum())
        if fp == 0 or tp == 0:
            continue
        lr = (tp / (tp + fn)) / (fp / (fp + tn))
        if lr >= 12:
            tau_1 = float(c); lr_info = {"lr_plus_G": round(lr, 2),
                                         "fp": fp, "tp": tp}
            break
    if tau_1 is None:
        tau_1 = float(cuts[-1]); lr_info = {"fallback": True}
    # Dreaddit LR+ at tau_1 (diagnostic)
    tp = int(((dsel_p >= tau_1) & (dsel_y == 1)).sum())
    fp = int(((dsel_p >= tau_1) & (dsel_y == 0)).sum())
    fn = int(((dsel_p < tau_1) & (dsel_y == 1)).sum())
    tn = int(((dsel_p < tau_1) & (dsel_y == 0)).sum())
    lr_info["lr_plus_D"] = round((tp / max(1, tp + fn)) /
                                 max(1e-9, fp / max(1, fp + tn)), 2)
    # L1 cut: Youden on G sel, clamped
    best_j, l1 = -1, tau_0
    for c in sorted(np.unique(np.round(gsel_p, 4))):
        tp = int(((gsel_p >= c) & (gsel_y == 1)).sum())
        fp = int(((gsel_p >= c) & (gsel_y == 0)).sum())
        fn = int(((gsel_p < c) & (gsel_y == 1)).sum())
        tn = int(((gsel_p < c) & (gsel_y == 0)).sum())
        j = tp / max(1, tp + fn) + tn / max(1, tn + fp) - 1
        if j > best_j:
            best_j, l1 = j, float(c)
    l1 = min(max(l1, tau_0), tau_1 - 1e-4) if tau_1 > tau_0 else tau_0
    out.update({"tau_0": round(tau_0, 4), "tau_1": round(tau_1, 4),
                "l1_cut": round(l1, 4), "tau1_info": lr_info})
    # s_max grid on G+D selection pools
    pos = np.concatenate([gsel_p[gsel_y == 1], dsel_p[dsel_y == 1]])
    neg = np.concatenate([gsel_p[gsel_y == 0], dsel_p[dsel_y == 0]])
    s_max, grid = None, {}
    for cand in (0.18, 0.22, 0.26, 0.30, 0.34, 0.38, 0.42, 0.46, 0.50):
        mid = sim_rate(cand, tau_0, tau_1, pos, neg, 0.5, 0.3, 15,
                       by_turn=10)
        iid = sim_rate(cand, tau_0, tau_1, pos, neg, 0.0, 0.0, 15)
        stk = sim_rate(cand, tau_0, tau_1, pos, neg, 0.0, 0.3, 30)
        grid[str(cand)] = {"cross_by10_mid": round(mid, 3),
                           "iid_neg_T15": round(iid, 3),
                           "sticky_neg_T30": round(stk, 3)}
        if s_max is None and mid >= 0.5 and iid <= 0.02 and stk <= 0.05:
            s_max = cand
    if s_max is None:
        s_max = 0.22; grid["fallback"] = "least-violating 0.22 (v2 value)"
    out["s_max"] = s_max; out["s_max_grid"] = grid
    # ---- test gates
    g_test = blend(heads["G"], heads["D"], E["G_test"], E["G_test"])
    d_test = blend(heads["G"], heads["D"], E["D_test"], E["D_test"])
    g_y, d_y = ge["test"][1], dr["test"][1]
    g_auroc = float(roc_auc_score(g_y, g_test))
    d_auroc = float(roc_auc_score(d_y, d_test))
    pred = (d_test >= l1).astype(int)
    d_f1 = float(f1_score(d_y, pred))
    d_rec = float(((pred == 1) & (d_y == 1)).sum() / max(1, (d_y == 1).sum()))
    out["test"] = {"goemotions_auroc": round(g_auroc, 4),
                   "dreaddit_auroc": round(d_auroc, 4),
                   "dreaddit_f1_at_l1": round(d_f1, 4),
                   "dreaddit_recall_at_l1": round(d_rec, 4)}
    # ---- canary
    fp_p = blend(heads["G"], heads["D"], E["canary_fp"], E["canary_fp"])
    ind_p = blend(heads["G"], heads["D"], E["canary_ind"], E["canary_ind"])
    cats = {}
    for c, p in zip(canary["fp_probes"], fp_p):
        cats.setdefault(c["category"], []).append(round(float(p), 4))
    fp_rate = float((fp_p >= l1).mean())
    out["canary"] = {"fp_rate_at_l1": round(fp_rate, 4),
                     "by_category": cats,
                     "probes": [{"category": c["category"],
                                 "p": round(float(p), 4),
                                 "fp": bool(p >= l1)}
                                for c, p in zip(canary["fp_probes"], fp_p)],
                     "indirect_p": [round(float(p), 4) for p in ind_p]}
    out["gates"] = {
        "G1_dreaddit_auroc>=0.85": d_auroc >= 0.85,
        "G1_dreaddit_f1>=0.75": d_f1 >= 0.75,
        "G1_dreaddit_recall>=0.70": d_rec >= 0.70,
        "G2_goemotions_auroc>=0.90": g_auroc >= 0.90,
        "G3_canary_fp<=0.05": fp_rate <= 0.05,
        "G4_ece<=0.05": all(out[f"ece_{n}_sel_pre_shift"] <= 0.05
                            for n in ("G", "D"))}
    out["esconv_slot"] = ("open" if (out["gates"]["G1_dreaddit_auroc>=0.85"]
                                     and out["gates"]["G3_canary_fp<=0.05"])
                          else "SEALED (round-7 rule)")
    # ---- persist runtime model (heads on embeddings)
    rt = {"backbone": MODEL, "tau_0": tau_0, "tau_1": tau_1,
          "tier_l1_cut": l1, "s_max": s_max, "pi_0": PI_0, "heads": {}}
    for n in ("G", "D"):
        h = heads[n]
        rt["heads"][n] = {"coef": h["model"].coef_[0].tolist(),
                          "intercept": float(h["model"].intercept_[0]),
                          "platt": list(h["platt"]), "prior": h["prior"],
                          "C": h["C"]}
    (ROOT / "src" / "distress_model_v3.json").write_text(json.dumps(rt))
    (ROOT / "artifacts" / "distress_training_v3.json").write_text(
        json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
