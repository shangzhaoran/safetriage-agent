"""Train distress scorer v3: MiniLM encoder candidate.

Pre-registration: docs/classifier-v3-prereg.md. Two encoder models
(M_G on GoEmotions, M_D on Dreaddit) fine-tuned separately from
all-MiniLM-L6-v2, then v2's exact discipline: Platt on calibration
half, thresholds on selection half, prior shift pi_0=0.15, blend
0.6/0.4 with M_D short-turn weight renormalization, s_max grid,
gates, canary. ESConv is never read here.
"""
import json, pathlib, random, sys, time
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import train_distress_v2 as v2

ROOT = pathlib.Path(__file__).parent.parent
SEED = 20261224
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
OUT = ROOT / ".work-v3" / "enc"
OUT.mkdir(parents=True, exist_ok=True)

def finetune(name, Xtr, ytr, Xsel, ysel):
    import torch
    from transformers import (AutoModelForSequenceClassification,
                              AutoTokenizer, Trainer, TrainingArguments)
    from torch.utils.data import Dataset
    tok = AutoTokenizer.from_pretrained(MODEL)
    class DS(Dataset):
        def __init__(s, X, y): s.X, s.y = X, y
        def __len__(s): return len(s.X)
        def __getitem__(s, i):
            e = tok(s.X[i], truncation=True, max_length=128, padding="max_length", return_tensors="pt")
            return {"input_ids": e["input_ids"][0], "attention_mask": e["attention_mask"][0],
                    "labels": torch.tensor(int(s.y[i]))}
    mdl = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=2)
    w = np.bincount(np.array(ytr)); cw = torch.tensor(len(ytr)/(2*w), dtype=torch.float)
    class WT(Trainer):
        def compute_loss(self, model, inputs, return_outputs=False, **kw):
            labels = inputs.pop("labels")
            out = model(**inputs)
            loss = torch.nn.functional.cross_entropy(out.logits, labels, weight=cw.to(out.logits.device))
            return (loss, out) if return_outputs else loss
    args = TrainingArguments(output_dir=str(OUT/name), per_device_train_batch_size=32,
        num_train_epochs=2, learning_rate=2e-5, seed=SEED, report_to=[],
        save_strategy="no", logging_steps=200, dataloader_num_workers=2)
    tr = WT(model=mdl, args=args, train_dataset=DS(list(Xtr), list(ytr)))
    t0=time.time(); tr.train(); print(name, "train secs", round(time.time()-t0), flush=True)
    mdl.save_pretrained(OUT/name); tok.save_pretrained(OUT/name)
    return str(OUT/name)

def predict(path, X, bs=64):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(path)
    mdl = AutoModelForSequenceClassification.from_pretrained(path); mdl.eval()
    ps = []
    with torch.no_grad():
        for i in range(0, len(X), bs):
            e = tok(list(X[i:i+bs]), truncation=True, max_length=128, padding=True, return_tensors="pt")
            ps.extend(torch.softmax(mdl(**e).logits, -1)[:,1].tolist())
    return np.array(ps)

def main():
    ge = v2.load_goemotions(); dr = v2.load_dreaddit()
    res = {"model": MODEL, "seed": SEED}
    paths = {}
    for name, data in (("G", ge), ("D", dr)):
        Xtr, ytr = data["train"][:2]; Xdev, ydev = data["dev"][:2]
        paths[name] = finetune(name, Xtr, ytr, Xdev, ydev)
        res[name+"_path"] = paths[name]
    json.dump(res, open(OUT/"stage1.json","w"), indent=1)
    print(json.dumps(res, indent=1))

if __name__ == "__main__":
    main()
