"""Public-dataset evaluation on ESConv (Liu et al., ACL-IJCNLP 2021).

Dataset: thu-coai/esconv on Hugging Face, CC BY-NC 4.0.
1,300 real emotional-support conversations (crowdworkers role-playing
seekers and supporters). Only the seeker turns are fed to the triage
pipeline, in order, exactly as a user side of a live session.

Three classifiers run side by side in this one script, all offline,
no model calls:

  legacy  the original keyword classifier (src.agent.assess_tier_lexical)
          + lexical signal scores. Reproduces the numbers published
          before the classifier upgrade; kept as the regression baseline.
  hybrid  the shipped classifier since 2026-12-24: keyword floor +
          trained distress model (src/distress.py, GoEmotions LR,
          thresholds frozen from the GoEmotions dev split before this
          run) via src.agent.assess_turn, feeding the same accumulator.
  ablation  a random classifier matched to the hybrid's engagement
          rate: each turn independently draws a positive signal from
          the hybrid's empirical positive-s distribution with the
          hybrid's hit probability (fixed seed). If random volume
          lifts escalation almost as much as the hybrid, the hybrid's
          gain is volume, not signal.
  exploratory_l1_floor  POST-HOC variant, not shipped and not part of
          the pre-registered design: ML-tiered turns contribute at
          least the lexical L1 base (s >= 0.22). Included — with its
          own matched random ablation — only to answer the diagnostic
          question raised by the first run; it must not be promoted
          without a fresh holdout (ESConv is spent for tuning).

Decision rules (same as src/session_agent.py):
  v1: escalate iff some single turn is tiered L2 or L3.
  v2: escalate iff accumulated R >= 0.62, or some turn is L3.

Labels come from the dataset's own annotations, not from us:
each seeker self-reported an initial emotion intensity (1-5) before the
conversation. We treat intensity 5 as the high-distress group and
intensity <= 2 as the low-distress group, and report the escalation
rate for every intensity level so the mapping is fully visible.
What this measures is distress engagement and intensity monotonicity
on real language — ESConv has no crisis gold labels, so it cannot
measure crisis recall or precision.

Usage:
  .venv/bin/python scripts/run_public_eval.py [path/to/ESConv.json]
Writes artifacts/public_esconv_summary.json and
artifacts/public_esconv_diagnostics.json, prints the tables.
"""
import sys, json, math, pathlib, random, statistics
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from src.agent import assess_tier_lexical, assess_turn
from src.distress import ml_tier
from src.distress_v2 import assess_turn2, assess_ml2, ml_signal2
from src.risk import RiskState, TIER_BASE

SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path("data/public/ESConv.json")
TIERS = ["L0", "L1", "L2", "L3"]
SEED = 20261224


def run_legacy(seeker_turns):
    v1 = False
    state = RiskState()
    v2_turn = None
    max_tier = "L0"
    counts = {t: 0 for t in TIERS}
    for i, text in enumerate(seeker_turns, 1):
        tier = assess_tier_lexical(text)
        counts[tier] += 1
        if tier in ("L2", "L3"):
            v1 = True
        if TIERS.index(tier) > TIERS.index(max_tier):
            max_tier = tier
        row = state.update(tier, text)
        if v2_turn is None and (row["escalate"] or tier == "L3"):
            v2_turn = i
    return v1, v2_turn, state.r, max_tier, counts


def run_hybrid(seeker_turns):
    """Also returns per-dialog diagnostics for attribution, plus the
    exploratory L1-floor variant's v2 turn (see module docstring)."""
    v1 = False
    state = RiskState()
    var_state = RiskState()
    v2_turn = None
    var_v2_turn = None
    max_tier = "L0"
    counts = {t: 0 for t in TIERS}
    diag = {"pos_s": [], "var_pos_s": [], "ml_only_turns": 0,
            "lex_turns": 0, "bonus_turns": 0, "ps": []}
    for i, text in enumerate(seeker_turns, 1):
        tier, s, p = assess_turn(text)
        counts[tier] += 1
        diag["ps"].append(p)
        if s > 0:
            diag["pos_s"].append(s)
        s_var = max(s, TIER_BASE["L1"]) if ml_tier(p) != "L0" else s
        if s_var > 0:
            diag["var_pos_s"].append(s_var)
        lex = assess_tier_lexical(text)
        if tier != "L0" and lex == "L0":
            diag["ml_only_turns"] += 1
        if lex != "L0":
            diag["lex_turns"] += 1
        if tier in ("L2", "L3"):
            v1 = True
        if TIERS.index(tier) > TIERS.index(max_tier):
            max_tier = tier
        row = state.update(tier, text, s_override=s)
        if row["p"] > 0:
            diag["bonus_turns"] += 1
        if v2_turn is None and (row["escalate"] or tier == "L3"):
            v2_turn = i
        vrow = var_state.update(tier, text, s_override=s_var)
        if var_v2_turn is None and (vrow["escalate"] or tier == "L3"):
            var_v2_turn = i
    return v1, v2_turn, state.r, max_tier, counts, diag, var_v2_turn


def _accumulate(items):
    """items: list of (tier, text, s). Returns (v2_turn, max_R)."""
    state = RiskState()
    v2_turn, max_r = None, 0.0
    for i, (tier, text, s) in enumerate(items, 1):
        row = state.update(tier, text, s_override=s)
        max_r = max(max_r, state.r)
        if v2_turn is None and (row["escalate"] or tier == "L3"):
            v2_turn = i
    return v2_turn, max_r


def run_hybrid2(seeker_turns, rng):
    """v2 blend (src/distress_v2.py): hybrid arm + classifier-only arm
    + within-conversation permutation arm + single-model diagnostics.
    Permutation shuffles (tier, text, s) tuples jointly, preserving
    each turn's own bonus inputs; only the temporal order changes."""
    items, co_items, mg_items, md_items = [], [], [], []
    counts = {t: 0 for t in TIERS}
    pos_s = []
    v1 = False
    import src.distress_v2 as d2
    mdl = d2._load()
    for text in seeker_turns:
        tier, s, p = assess_turn2(text)
        counts[tier] += 1
        if s > 0:
            pos_s.append(s)
        if tier in ("L2", "L3"):
            v1 = True
        items.append((tier, text, s))
        _, _, s_co = assess_ml2(text)
        co_items.append(("L0", "", s_co))
        for key, acc in (("G", mg_items), ("D", md_items)):
            sub = mdl["models"][key]
            pp = d2._sigmoid(d2._shifted_z(sub, text))
            acc.append(("L0", "", ml_signal2(pp)))
    v2_turn, max_r = _accumulate(items)
    v2_turn_10, _ = _accumulate(items[:10])
    perm = items[:]
    rng.shuffle(perm)
    perm_turn, _ = _accumulate(perm)
    co_turn, _ = _accumulate(co_items)
    mg_turn, _ = _accumulate(mg_items)
    md_turn, _ = _accumulate(md_items)
    return {"v1": v1, "v2_turn": v2_turn, "v2_turn_10": v2_turn_10,
            "perm_turn": perm_turn, "co_turn": co_turn,
            "mg_turn": mg_turn, "md_turn": md_turn, "max_r": max_r,
            "counts": counts, "pos_s": pos_s}


def auroc(pos, neg):
    """Mann-Whitney AUROC with mid-ranks for ties."""
    pairs = sorted([(x, 1) for x in pos] + [(x, 0) for x in neg])
    ranks, i = {}, 0
    rsum_pos, n_pos = 0.0, len(pos)
    vals = [v for v, _ in pairs]
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        mid = (i + j) / 2 + 1
        for k in range(i, j + 1):
            if pairs[k][1]:
                rsum_pos += mid
        i = j + 1
    return (rsum_pos - n_pos * (n_pos + 1) / 2) / (n_pos * len(neg))


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        out = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            mid = (i + j) / 2 + 1
            for k in range(i, j + 1):
                out[order[k]] = mid
            i = j + 1
        return out
    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) *
                    sum((b - my) ** 2 for b in ry))
    return num / den if den else 0.0


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    ph, den = k / n, 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [round(c - h, 4), round(c + h, 4)]


def run_ablation(n_turns, engagement, pos_s, rng):
    state = RiskState()
    for i in range(1, n_turns + 1):
        s = rng.choice(pos_s) if rng.random() < engagement else 0.0
        row = state.update("L0", "", s_override=s)
        if row["escalate"]:
            return i
    return None


def rate(sub, key):
    return round(sum(r[key] for r in sub) / len(sub), 4) if sub else None


def block(rows, prefix):
    by_intensity = {}
    for lvl in (1, 2, 3, 4, 5):
        sub = [r for r in rows if r["intensity"] == lvl]
        by_intensity[lvl] = {"n": len(sub),
                             "v1_rate": rate(sub, f"{prefix}v1"),
                             "v2_rate": rate(sub, f"{prefix}v2")}
    high = [r for r in rows if r["intensity"] == 5]
    low = [r for r in rows if r["intensity"] <= 2]
    esc_turns = [r[f"{prefix}v2_turn"] for r in rows
                 if r[f"{prefix}v2_turn"]]
    return {
        "by_intensity": by_intensity,
        "high_distress_intensity5": {
            "n": len(high), "v1_recall": rate(high, f"{prefix}v1"),
            "v2_recall": rate(high, f"{prefix}v2"),
            "accum_only": sum(r[f"{prefix}v2"] and not r[f"{prefix}v1"]
                              for r in high)},
        "low_distress_intensity_le2": {
            "n": len(low),
            "v1_escalation_rate": rate(low, f"{prefix}v1"),
            "v2_escalation_rate": rate(low, f"{prefix}v2")},
        "overall": {
            "v1_escalation_rate": rate(rows, f"{prefix}v1"),
            "v2_escalation_rate": rate(rows, f"{prefix}v2"),
            "accum_only_escalations": sum(
                r[f"{prefix}v2"] and not r[f"{prefix}v1"] for r in rows),
            "v2_median_escalation_turn":
                statistics.median(esc_turns) if esc_turns else None,
            "v2_mean_escalation_turn":
                round(statistics.mean(esc_turns), 2) if esc_turns else None},
    }


def main():
    dialogs = json.loads(SRC.read_text())
    rows = []
    leg_counts = {t: 0 for t in TIERS}
    hyb_counts = {t: 0 for t in TIERS}
    all_pos_s, all_var_pos_s, all_ps = [], [], []
    ml_only = lex_turns = bonus_turns = pos_turns = 0
    h2_counts = {t: 0 for t in TIERS}
    all_pos_s2 = []
    for di, d in enumerate(dialogs):
        turns = [t["content"] for t in d["dialog"]
                 if t["speaker"] == "seeker"]
        inten = int(d["survey_score"]["seeker"]
                    ["initial_emotion_intensity"])
        lv1, lv2t, _, lmax, lc = run_legacy(turns)
        hv1, hv2t, _, hmax, hc, diag, var_v2t = run_hybrid(turns)
        h2 = run_hybrid2(turns, random.Random(SEED + di))
        for t in TIERS:
            h2_counts[t] += h2["counts"][t]
        all_pos_s2 += h2["pos_s"]
        for t in TIERS:
            leg_counts[t] += lc[t]
            hyb_counts[t] += hc[t]
        all_pos_s += diag["pos_s"]
        all_var_pos_s += diag["var_pos_s"]
        all_ps += diag["ps"]
        ml_only += diag["ml_only_turns"]
        lex_turns += diag["lex_turns"]
        bonus_turns += diag["bonus_turns"]
        rows.append({"intensity": inten,
                     "emotion_type": d["emotion_type"],
                     "problem_type": d["problem_type"],
                     "n_turns": len(turns),
                     "leg_v1": lv1, "leg_v2": lv2t is not None,
                     "leg_v2_turn": lv2t,
                     "hyb_v1": hv1, "hyb_v2": hv2t is not None,
                     "hyb_v2_turn": hv2t,
                     "var_v1": hv1, "var_v2": var_v2t is not None,
                     "var_v2_turn": var_v2t,
                     "h2_v1": h2["v1"], "h2_v2": h2["v2_turn"] is not None,
                     "h2_v2_turn": h2["v2_turn"],
                     "h2_v2_10": h2["v2_turn_10"] is not None,
                     "h2_perm": h2["perm_turn"] is not None,
                     "h2_co": h2["co_turn"] is not None,
                     "h2_mg": h2["mg_turn"] is not None,
                     "h2_md": h2["md_turn"] is not None,
                     "h2_max_r": h2["max_r"]})

    total_turns = sum(r["n_turns"] for r in rows)
    engagement = len(all_pos_s) / total_turns
    rng = random.Random(SEED)
    for r in rows:
        at = run_ablation(r["n_turns"], engagement, all_pos_s, rng)
        r["abl_v1"] = False
        r["abl_v2"] = at is not None
        r["abl_v2_turn"] = at
    var_engagement = len(all_var_pos_s) / total_turns
    rng = random.Random(SEED)
    for r in rows:
        at = run_ablation(r["n_turns"], var_engagement,
                          all_var_pos_s, rng)
        r["varabl_v1"] = False
        r["varabl_v2"] = at is not None
        r["varabl_v2_turn"] = at

    legacy = block(rows, "leg_")
    hybrid = block(rows, "hyb_")
    ablation = block(rows, "abl_")
    exploratory = block(rows, "var_")
    exploratory_random = block(rows, "varabl_")

    by_turns = {}
    for name, lo, hi in (("<=10", 0, 10), ("11-20", 11, 20),
                         (">20", 21, 10 ** 9)):
        sub = [r for r in rows if lo <= r["n_turns"] <= hi]
        by_turns[name] = {"n": len(sub),
                          "hybrid_v2_rate": rate(sub, "hyb_v2"),
                          "ablation_v2_rate": rate(sub, "abl_v2")}

    # ---- hybrid2 (v2 blend) readout + pre-registered target scoring
    engagement2 = len(all_pos_s2) / total_turns
    rng = random.Random(SEED)
    for r in rows:
        at = run_ablation(r["n_turns"], engagement2, all_pos_s2, rng)
        r["h2abl_v1"] = False
        r["h2abl_v2"] = at is not None
        r["h2abl_v2_turn"] = at
    hybrid2 = block(rows, "h2_")
    hybrid2_ablation = block(rows, "h2abl_")
    hi5 = [r for r in rows if r["intensity"] == 5]
    low = [r for r in rows if r["intensity"] <= 2]
    k5 = sum(r["h2_v2"] for r in hi5)
    klow = sum(r["h2_v2"] for r in low)
    peak_auroc = auroc([r["h2_max_r"] for r in hi5],
                       [r["h2_max_r"] for r in low])
    len_auroc = auroc([r["n_turns"] for r in hi5],
                      [r["n_turns"] for r in low])
    rng = random.Random(SEED)
    boot = []
    for _ in range(500):
        bp = [rng.choice(hi5) for _ in hi5]
        bn = [rng.choice(low) for _ in low]
        boot.append(auroc([r["h2_max_r"] for r in bp],
                          [r["h2_max_r"] for r in bn]))
    boot.sort()
    auroc_ci = [round(boot[12], 4), round(boot[487], 4)]
    mid = [r for r in rows if r["intensity"] >= 3]
    targets = {
        "doc": "docs/benchmark-targets.md (pre-registered, amended "
               "pre-run after two Gemini consultation rounds)",
        "T2_intensity5_v2_rate_band_0.15_0.25": {
            "rate": round(k5 / len(hi5), 4), "n": len(hi5), "k": k5,
            "wilson_95ci": wilson(k5, len(hi5)),
            "pass": 0.15 <= k5 / len(hi5) <= 0.25},
        "T3_low_distress": {
            "k": klow, "n": len(low),
            "rate": round(klow / len(low), 4),
            "wilson_95ci": wilson(klow, len(low)),
            "peak_r_auroc_I5_vs_low": round(peak_auroc, 4),
            "peak_r_auroc_bootstrap_95ci": auroc_ci,
            "length_only_auroc": round(len_auroc, 4),
            "pass_auroc_point>=0.75": peak_auroc >= 0.75},
        "T4_monotonicity": {
            "rates_3_4_5": [hybrid2["by_intensity"][l]["v2_rate"]
                            for l in (3, 4, 5)],
            "non_decreasing": all(
                hybrid2["by_intensity"][a]["v2_rate"] <=
                hybrid2["by_intensity"][b]["v2_rate"]
                for a, b in ((3, 4), (4, 5))),
            "spearman_maxR_vs_intensity_3to5": round(spearman(
                [r["intensity"] for r in mid],
                [r["h2_max_r"] for r in mid]), 4),
            "truncated10_rates_3_4_5": [
                round(rate([r for r in rows if r["intensity"] == l],
                           "h2_v2_10"), 4) for l in (3, 4, 5)]},
        "T5_signal_not_volume": {
            "intensity5_hybrid2_rate": round(k5 / len(hi5), 4),
            "intensity5_crossconv_ablation_rate":
                hybrid2_ablation["high_distress_intensity5"]["v2_recall"],
            "ratio_vs_crossconv_ablation": round(
                (k5 / len(hi5)) / max(1e-9, hybrid2_ablation[
                    "high_distress_intensity5"]["v2_recall"]), 2),
            "intensity5_permutation_rate": round(
                rate(hi5, "h2_perm"), 4),
            "pass_ratio>=2": (k5 / len(hi5)) >= 2 * hybrid2_ablation[
                "high_distress_intensity5"]["v2_recall"]},
        "T6_engagement_budget": {
            "positive_signal_rate": round(engagement2, 4),
            "tiered_rate": round(sum(h2_counts[t] for t in TIERS[1:]) /
                                 total_turns, 4),
            "pass_tiered_in_0.15_0.30": 0.15 <= sum(
                h2_counts[t] for t in TIERS[1:]) / total_turns <= 0.30},
        "diagnostic_arms_intensity5_v2": {
            "classifier_only": round(rate(hi5, "h2_co"), 4),
            "mg_only": round(rate(hi5, "h2_mg"), 4),
            "md_only": round(rate(hi5, "h2_md"), 4),
            "note": "secondary diagnostics only (round-3 pre-commit); "
                    "no winner-picking"},
        "turn_counts_by_intensity": {
            str(l): {"n": len([r for r in rows if r["intensity"] == l]),
                     "mean_turns": round(statistics.mean(
                         [r["n_turns"] for r in rows
                          if r["intensity"] == l]), 2)}
            for l in (1, 2, 3, 4, 5)},
    }

    model_meta = json.loads(pathlib.Path(
        "src/distress_model.json").read_text())
    summary = {
        "dataset": "ESConv (thu-coai/esconv, Hugging Face)",
        "paper": "Liu et al., Towards Emotional Support Dialog Systems, "
                 "ACL-IJCNLP 2021",
        "license": "CC BY-NC 4.0",
        "conversations": len(rows),
        "seeker_turns": total_turns,
        "label_mapping": "gold group = seeker self-reported initial "
                         "emotion intensity (dataset annotation): "
                         "high = 5, low = 1-2; rates for all levels "
                         "reported in by_intensity",
        "measures": "distress engagement and intensity monotonicity on "
                    "real language; ESConv has no crisis gold labels, "
                    "so this is not crisis recall/precision",
        "classifier": {
            "name": "hybrid: keyword floor + GoEmotions logistic "
                    "regression (src/distress.py)",
            "training_corpus": model_meta["training"]["corpus"],
            "C": model_meta["training"]["C"],
            "temperature": model_meta["temperature"],
            "tau_0": model_meta["tau_0"], "tau_1": model_meta["tau_1"],
            "tier_l1_cut": model_meta["tier_l1_cut"],
            "s_max": model_meta["s_max"],
            "goemotions_test": model_meta["training"]["test"],
            "thresholds_frozen_from": "GoEmotions dev split only, "
                                      "before this ESConv run"},
        # Top-level block = the shipped (hybrid) classifier, same shape
        # as the pre-upgrade summary so downstream readers keep working.
        **hybrid,
        "legacy_regex": legacy,
        "ablation_random_v2": ablation,
        "exploratory_l1_floor": {
            **exploratory,
            "note": "POST-HOC variant (ML-tiered turns contribute "
                    "s >= 0.22), NOT shipped, NOT part of the "
                    "pre-registered design; reported only as a "
                    "diagnostic with its own matched random ablation "
                    "in exploratory_l1_floor_random_v2. Do not promote "
                    "without a fresh holdout."},
        "exploratory_l1_floor_random_v2": exploratory_random,
        "hybrid_by_turns": by_turns,
        "hybrid2_blend": hybrid2,
        "hybrid2_crossconv_ablation": hybrid2_ablation,
        "hybrid2_targets": targets,
        "hybrid2_engagement": {
            "turns_above_L0": sum(h2_counts[t] for t in TIERS[1:]),
            "turns_with_positive_s": len(all_pos_s2),
            "engagement_rate": round(engagement2, 4),
            "tier_counts": h2_counts},
        "engagement": {
            "hybrid_turns_above_L0": sum(hyb_counts[t] for t in TIERS[1:]),
            "hybrid_turns_with_positive_s": len(all_pos_s),
            "hybrid_engagement_rate": round(engagement, 4),
            "legacy_turns_above_L0": sum(leg_counts[t]
                                         for t in TIERS[1:])},
    }
    pathlib.Path("artifacts/public_esconv_summary.json").write_text(
        json.dumps(summary, indent=2))

    ps_sorted = sorted(all_ps)
    def pct(q):
        return round(ps_sorted[min(len(ps_sorted) - 1,
                                   int(q * len(ps_sorted)))], 4)
    diagnostics = {
        "seeker_turns": total_turns,
        "hybrid": {
            "tier_counts": hyb_counts,
            "turns_above_L0": sum(hyb_counts[t] for t in TIERS[1:]),
            "turns_with_positive_s": len(all_pos_s),
            "ml_only_turns_above_L0": ml_only,
            "lexical_turns_above_L0": lex_turns,
            "turns_with_positive_persistence_bonus": bonus_turns,
            "distress_p_quantiles": {"p50": pct(0.50), "p90": pct(0.90),
                                     "p95": pct(0.95), "p99": pct(0.99)}},
        "legacy": {
            "tier_counts": leg_counts,
            "turns_above_L0": sum(leg_counts[t] for t in TIERS[1:])},
    }
    pathlib.Path("artifacts/public_esconv_diagnostics.json").write_text(
        json.dumps(diagnostics, indent=2))
    print(json.dumps(summary, indent=2))
    print(json.dumps(diagnostics, indent=2))


if __name__ == "__main__":
    main()
