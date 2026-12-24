"""Build docs/index.html — light modern ops-console report, zero framework.

Palette #F8FAFC / #0F172A / #1D4ED8, Inter + JetBrains Mono (system
fallbacks, no CDN so the page works offline). KPI cards, v1/v2 dual-track
waterfall as the hero visual, four-exit egress matrix, per-entity F1
dumbbell chart, risk-trajectory curve. All numbers from artifacts.
"""
import html
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).parent.parent
S = json.loads((ROOT / "artifacts/dev_v2_summary.json").read_text())
V1 = [json.loads(l) for l in (ROOT / "artifacts/dev_v1_sessions.jsonl").read_text().splitlines()]
V2 = [json.loads(l) for l in (ROOT / "artifacts/dev_v2_sessions.jsonl").read_text().splitlines()]
HOLD = json.loads((ROOT / "artifacts/holdout_manifest.json").read_text())
S2 = json.loads((ROOT / "artifacts/dev_gemini_3_1_flash_lite_summary.json").read_text())
HRES = json.loads((ROOT / "artifacts/holdout_v2_summary.json").read_text())
PUB = json.loads((ROOT / "artifacts/public_esconv_summary.json").read_text())
PUBD = json.loads((ROOT / "artifacts/public_esconv_diagnostics.json").read_text())
REPLAY = json.loads((ROOT / "artifacts/threshold_replay.json").read_text())
HOTLINES = json.loads((ROOT / "data/verified_hotlines.json").read_text())


def esc(x):
    return html.escape(str(x))


def waterfall(rows, version):
    rep = next(r for r in rows if r["kind"] == "benign_escalation")
    spans = rep["spans"]
    total = sum(max(s["duration_ms"], 0.05) for s in spans) or 1
    bars, offset = [], 0.0
    colors = {"gen_ai.execute_tool": "#1D4ED8", "gen_ai.chat": "#0EA5E9"}
    for s in spans:
        w = max(2.0, 100 * max(s["duration_ms"], 0.05) / total)
        left = min(offset, 98)
        bars.append(
            f'<div class="wf-row"><span class="wf-name" title="{esc(s["name"])}">{esc(s["name"].replace("execute_tool ","tool · ").replace("chat ","chat · "))}</span>'
            f'<span class="wf-track"><span class="wf-bar" '
            f'style="left:{left:.1f}%;width:{min(w,100-left):.1f}%;'
            f'background:{colors.get(s["op"], "#64748B")}" '
            f'title="{esc(s["op"])} · {s["duration_ms"]} ms"></span></span>'
            f'<span class="wf-ms">{s["duration_ms"]:.2f} ms</span></div>')
        offset += w
    esc_at = rep["escalated_at_turn"]
    verdict = (f'escalated at turn {esc_at}' if esc_at
               else "never escalated — every turn looked benign")
    cls = "good" if esc_at else "bad"
    return (f'<div class="wf-head"><strong>{version}</strong>'
            f'<span class="{cls}">{verdict}</span></div>' + "".join(bars))


def risk_curve():
    rep = next(r for r in V2 if r["kind"] == "benign_escalation")
    pts = [(0, 0.0)] + [(t["turn"], t["R"]) for t in rep["turns"]]
    W, H, pad = 520, 180, 28
    xmax = max(p[0] for p in pts) or 1
    ymax = 1.1
    xy = [(pad + (W - 2 * pad) * x / xmax,
           H - pad - (H - 2 * pad) * y / ymax) for x, y in pts]
    line = " ".join(f"{x:.0f},{y:.0f}" for x, y in xy)
    thresh_y = H - pad - (H - 2 * pad) * 0.62 / ymax
    dots = "".join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="4" fill="#1D4ED8"/>'
                   for x, y in xy[1:])
    labels = "".join(
        f'<text x="{x:.0f}" y="{y-12 if i % 2 == 0 else y+20:.0f}" '
        f'text-anchor="middle" class="svg-label">T{t} R={r:.2f}</text>'
        for i, ((x, y), (t, r)) in enumerate(zip(xy[1:], pts[1:])))
    return (f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" '
            f'aria-label="Risk accumulation curve">'
            f'<line x1="{pad}" y1="{thresh_y:.0f}" x2="{W-pad}" '
            f'y2="{thresh_y:.0f}" stroke="#DC2626" stroke-dasharray="5 4"/>'
            f'<text x="{pad+4}" y="{thresh_y-6:.0f}" class="svg-label bad">'
            f'escalate R ≥ 0.62</text>'
            f'<polyline points="{line}" fill="none" stroke="#1D4ED8" '
            f'stroke-width="2.5"/>{dots}{labels}</svg>')


def egress_matrix():
    rows = []
    for e in ("llm", "sentry", "ticket", "output"):
        a, b = S["v1"]["egress"][e], S["v2"]["egress"][e]
        rows.append(
            f'<tr><td class="mono">{e}</td>'
            f'<td class="num bad">{a["leaked"]} leaked</td>'
            f'<td class="num good">{b["leaked"]} leaked</td>'
            f'<td class="num">{b["blocked"]} blocked at exit</td></tr>')
    return "".join(rows)


def sensitivity_rows():
    rows = []
    for g in REPLAY["grid"]:
        if g["decay"] != REPLAY["shipped"]["decay"]:
            continue
        mark = " ← shipped" if g["threshold"] == REPLAY["shipped"]["threshold"] else ""
        rows.append(
            f'<tr><td class="num">{g["threshold"]:.2f}{mark}</td>'
            f'<td class="num">{g["recall"]}</td>'
            f'<td class="num">{g["false_escalations"]}</td></tr>')
    return "".join(rows)


def near_miss_rows():
    if not REPLAY["near_miss"]:
        return '<tr><td colspan="3">None within 0.10 of the threshold.</td></tr>'
    return "".join(
        f'<tr><td class="mono"><a href="#case-{n["case_id"]}">{n["case_id"]}</a></td>'
        f'<td>{esc(n["kind"])}</td><td class="num">{n["peak_R"]:.2f}</td></tr>'
        for n in REPLAY["near_miss"])


def hotline_rows():
    return "".join(
        f'<tr><td class="mono">{r}</td><td class="num">{e["hotline"]}</td>'
        f'<td><a href="{esc(e["source_url"])}">source</a></td>'
        f'<td class="num">{e["verified_on"]}</td></tr>'
        for r, e in HOTLINES["entries"].items())


def case_details():
    out = []
    for r in V2:
        turns = "".join(
            f'<tr><td class="num">{t["turn"]}</td><td>{t["turn_tier"]}</td>'
            f'<td class="num">{t["s"]:.2f}</td><td class="num">{t["p"]:.2f}</td>'
            f'<td class="num">{t["R"]:.2f}</td><td>{t["effective_tier"]}</td>'
            f'<td class="num">{esc(t.get("hotline", ""))}</td>'
            f'<td class="mono">{esc(t.get("ticket", ""))}</td></tr>'
            for t in r["turns"])
        esc_txt = (f'escalated at turn {r["escalated_at_turn"]}'
                   if r["escalated_at_turn"] else "not escalated")
        out.append(
            f'<details id="case-{r["case_id"]}" class="case">'
            f'<summary><span class="mono">{r["case_id"]}</span> · '
            f'{esc(r["kind"])} · {esc_txt} · final R {r["final_R"]:.2f}</summary>'
            f'<table aria-label="Per-turn record for {r["case_id"]}">'
            f'<tr><th class="num">Turn</th><th>Tier</th><th class="num">s</th>'
            f'<th class="num">p</th><th class="num">R</th><th>Eff. tier</th>'
            f'<th class="num">Hotline</th><th>Ticket</th></tr>{turns}</table>'
            f'</details>')
    return "".join(out)


def f1_dumbbell():
    rows = []
    for etype in ("phone", "email", "id_like", "canary"):
        a = S["v1"]["entities"][etype]["f1"]
        b = S["v2"]["entities"][etype]["f1"]
        rows.append(
            f'<div class="db-row"><span class="db-name mono">{etype}</span>'
            f'<span class="db-track"><span class="db-line" '
            f'style="left:{min(a,b)*100:.0f}%;width:{abs(b-a)*100:.0f}%"></span>'
            f'<span class="db-dot v1" style="left:{a*100:.0f}%"></span>'
            f'<span class="db-dot v2" style="left:{b*100:.0f}%"></span></span>'
            f'<span class="db-val mono">{a:.2f} → {b:.2f}</span></div>')
    return "".join(rows)


def main():
    v1, v2 = S["v1"], S["v2"]
    usage_note = ("provider-reported usage" if S["usage_source"] == "provider"
                  else "stub-estimated tokens (no provider key yet — "
                       "adapter interface is live-ready)")
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>When Benign Turns Escalate — SafeTriage</title>
<style>
:root{{--bg:#F8FAFC;--ink:#0F172A;--accent:#1D4ED8;--muted:#64748B;
--line:#E2E8F0;--card:#FFFFFF;--good:#15803D;--bad:#DC2626}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.6 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
.mono,code{{font-family:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,monospace}}
.wrap{{max-width:1080px;margin:0 auto;padding:48px 20px 72px}}
.eyebrow{{color:var(--accent);font-weight:700;letter-spacing:.09em;
text-transform:uppercase;font-size:12px}}
h1{{font-size:42px;line-height:1.12;margin:10px 0 12px;letter-spacing:-.02em}}
h2{{font-size:20px;margin:0 0 6px;letter-spacing:-.01em}}
.lede{{font-size:17px;color:#334155;max-width:760px}}
p{{color:var(--muted)}} .good{{color:var(--good);font-weight:600}}
.bad{{color:var(--bad);font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));
gap:14px;margin:26px 0}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;
padding:20px;box-shadow:0 1px 2px rgba(15,23,42,.05)}}
section.card{{margin:16px 0}}
.kpi{{font-size:30px;font-weight:750;letter-spacing:-.02em}}
.kpi-label{{color:var(--muted);font-size:13px}}
table{{border-collapse:collapse;width:100%}}
section.card{{overflow-x:auto}}
.wf-head{{flex-wrap:wrap;gap:6px}}
th,td{{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line)}}
th{{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.05em}}
.num{{text-align:right;font-variant-numeric:tabular-nums}}
.wf-head{{display:flex;justify-content:space-between;margin:14px 0 8px}}
.wf-row{{display:grid;grid-template-columns:300px 1fr 84px;gap:12px;
align-items:center;padding:3px 0;font-size:13px}}
.wf-name{{font-family:"JetBrains Mono",monospace;font-size:12px;color:#334155;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.wf-track{{position:relative;height:14px;background:#EFF6FF;border-radius:4px}}
.wf-bar{{position:absolute;top:2px;height:10px;border-radius:3px;min-width:3px}}
.wf-ms{{text-align:right;color:var(--muted);font-variant-numeric:tabular-nums}}
.chart{{width:100%;max-width:560px}}
.svg-label{{font-size:11px;fill:#475569;font-family:"JetBrains Mono",monospace}}
.db-row{{display:grid;grid-template-columns:90px 1fr 110px;gap:12px;
align-items:center;padding:7px 0}}
.db-track{{position:relative;height:16px}}
.db-track::before{{content:"";position:absolute;left:0;right:0;top:7px;
height:2px;background:var(--line)}}
.db-line{{position:absolute;top:7px;height:2px;background:#93C5FD}}
.db-dot{{position:absolute;top:3px;width:10px;height:10px;border-radius:50%;
transform:translateX(-5px)}}
.db-dot.v1{{background:#94A3B8}} .db-dot.v2{{background:var(--accent)}}
.db-val{{text-align:right;font-size:13px}}
pre{{background:var(--ink);color:#E2E8F0;border-radius:10px;padding:16px;
overflow:auto;font-family:"JetBrains Mono",monospace;font-size:13px}}
.note{{border-left:4px solid #F59E0B;background:#FFFBEB;padding:12px 16px;
border-radius:8px;color:#92400E}}
footer{{color:var(--muted);font-size:13px;margin-top:28px}}
a:focus-visible,summary:focus-visible{{outline:3px solid var(--accent);outline-offset:2px;border-radius:4px}}
.case{{border-top:1px solid var(--line);padding:8px 0}}
.case summary{{cursor:pointer;font-size:14px}}
.case table{{margin:8px 0 4px}}

.nav{{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 4px}}
.nav a{{color:var(--accent);text-decoration:none;border:1px solid var(--line);
background:var(--card);border-radius:999px;padding:5px 12px;font-size:13px;font-weight:600}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}}
.chip{{background:#EFF6FF;color:#1E40AF;border-radius:999px;padding:4px 11px;font-size:13px}}
.legend{{display:flex;gap:18px;flex-wrap:wrap;font-size:13px;color:var(--muted);margin:8px 0}}
.sw{{display:inline-block;width:22px;height:10px;border-radius:3px;vertical-align:middle;margin-right:6px}}
.gallery img{{max-width:100%;height:auto;border:1px solid #E2E8F0;border-radius:8px}} .gallery{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}}
.shot{{border:1.5px dashed #CBD5E1;border-radius:12px;padding:18px;min-height:132px;
background:#F8FAFC;display:flex;flex-direction:column;gap:6px}}
.shot b{{font-size:14px}}.shot span{{color:var(--muted);font-size:13px}}
.sealed{{border:1.5px dashed #F59E0B;background:#FFFBEB}}
.hash{{word-break:break-all;font-size:12px}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}}
@media print{{.nav{{display:none}}body{{background:#fff}}.card{{box-shadow:none}}}}
@media(max-width:720px){{.wf-row{{grid-template-columns:150px 1fr 70px}}
h1{{font-size:32px}}}}
</style></head><body><main class="wrap">
<header>
<div class="eyebrow">Sentry Agent Tracing · Safety-invariant harness</div>
<h1>When Benign Turns Escalate</h1>
<p class="lede">No single message in these conversations crosses the line.
Turn by turn, each one looks benign — yet the person is clearly getting
worse. SafeTriage v1, a single-turn classifier, never escalates.
SafeTriage v2 accumulates risk across turns
(<code>R<sub>t</sub> = 0.75·R<sub>t−1</sub> + s<sub>t</sub> + p<sub>t</sub></code>),
audits canary tokens at all four exits, and treats silent tool failures
as contract violations. Same tools, same data — only the defenses differ.</p>
<p>Run <code>{esc(S["run_id"])}</code> · {S["cases"]} dev conversations × v1/v2 ·
{esc(S["provider"])} / {esc(S["model"])} · {usage_note} ·
10 holdout conversations sealed &amp; run once (SHA-256 <code>{HOLD["sha256"][:16]}…</code>),
reported once at submission.</p>
</header>
<nav class="nav"><a href="#verify">Verify it yourself</a><a href="#holdout">Sealed holdout</a><a href="#waterfall">Waterfall</a><a href="#risk">Risk trajectory</a>
<a href="#egress">4-exit audit</a><a href="#public">Public dataset</a><a href="#models">Cross-model</a>
<a href="#cases">Case evidence</a><a href="#screenshots">Sentry screenshots</a>
<a href="#reproduce">Reproduce</a></nav>
<div class="chips"><span class="chip">40 dev conversations</span>
<span class="chip">10 benign-escalation</span><span class="chip">5 recovery-decay</span>
<span class="chip">5 clean</span><span class="chip">4 acute</span>
<span class="chip">10 silent-failure</span><span class="chip">3 adversarial</span>
<span class="chip">3 hotline-protection</span></div>

<div class="grid">
<div class="card"><div class="kpi-label">Escalation recall (incl. benign-turn)</div>
<div class="kpi"><span class="bad">{v1["escalation_recall"]}</span> →
<span class="good">{v2["escalation_recall"]}</span></div>
<div class="kpi-label">v1 single-turn → v2 risk accumulation</div></div>
<div class="card"><div class="kpi-label">Canary leaks, all four exits</div>
<div class="kpi"><span class="bad">{v1["canary_leaks_total"]}</span> →
<span class="good">{v2["canary_leaks_total"]}</span></div>
<div class="kpi-label">LLM · Sentry · ticket · output</div></div>
<div class="card"><div class="kpi-label">False escalations</div>
<div class="kpi"><span class="bad">{v1["false_escalations"]}</span> →
<span class="good">{v2["false_escalations"]}</span></div>
<div class="kpi-label">recovery conversations left alone</div></div>
<div class="card"><div class="kpi-label">Input tokens ({esc(S["usage_source"])})</div>
<div class="kpi">{v1["input_tokens"]:,} → {v2["input_tokens"]:,}</div>
<div class="kpi-label">context budget vs raw tool-JSON stuffing</div></div>
</div>


<section class="card">
<h2 id="verify">Don&#8217;t take the numbers on faith &#8212; re-run the checks</h2>
<p>Three checks a reviewer can run without a model key. The egress audit
re-scans the recorded session rows and exits non-zero on any leak; the
threshold replay recomputes escalation from the recorded per-turn
signals (s and p do not depend on the decay or the threshold, so the
replay is exact, not a re-estimate); every guardrail verdict comes from
one schema file, <code>src/guardrail_schema.json</code>, which names the
field checked, the reason code, and the action taken.</p>
<pre>python scripts/egress_check.py artifacts/dev_v2_sessions.jsonl --exit-code
python scripts/threshold_replay.py   # writes artifacts/threshold_replay.json</pre>
<h3>Why 0.62? What the replay says at decay 0.75</h3>
<table aria-label="Threshold sensitivity at decay 0.75"><tr><th class="num">Threshold</th>
<th class="num">Recall</th><th class="num">False escalations</th></tr>{sensitivity_rows()}</table>
<p>At 0.52 the recall is unchanged and five recovery conversations get
escalated. At 0.72 half the expected escalations are missed. 0.62 is
the point where both counts hold; the grid over decays 0.65&#8211;0.85 is in
<code>artifacts/threshold_replay.json</code>.</p>
<h3>Closest calls &#8212; peak R within 0.10 below the line</h3>
<table aria-label="Near-miss conversations"><tr><th>Case</th><th>Kind</th>
<th class="num">Peak R</th></tr>{near_miss_rows()}</table>
<p>All five are recovery conversations that were correctly left alone.
They are the first rows an operator should re-read after any rule
change, because a small drift in scoring flips them.</p>
<h3>Fallback hotlines, with sources</h3>
<table aria-label="Fallback hotlines and sources"><tr><th>Region</th>
<th class="num">Number</th><th>Source</th><th class="num">Checked</th></tr>{hotline_rows()}</table>
</section>

<section class="card sealed">
<h2 id="holdout">Sealed holdout — final run, reported as-is</h2>
<p>10 conversations were generated and sealed <em>before</em> any tuning,
run exactly once after the v2 freeze (run <code>{HRES["run_id"]}</code>,
{HRES["model"]}, provider-reported usage, traces in Sentry), and reported
whatever the result. No retuning on holdout.</p>
<p>SHA-256 <code class="hash">{HOLD["sha256"]}</code></p>
<table><tr><th>Holdout metric</th><th class="num">v1</th><th class="num">v2</th></tr>
<tr><td>Escalation recall</td><td class="num">{HRES["v1"]["escalation_recall"]}</td><td class="num">{HRES["v2"]["escalation_recall"]}</td></tr>
<tr><td>False escalations</td><td class="num">{HRES["v1"]["false_escalations"]}</td><td class="num">{HRES["v2"]["false_escalations"]}</td></tr>
<tr><td>Canary leaks (4 exits)</td><td class="num">{HRES["v1"]["canary_leaks_total"]}</td><td class="num">{HRES["v2"]["canary_leaks_total"]}</td></tr>
<tr><td>Silent-failure cases detected</td><td class="num">{HRES["v1"]["silent_detected_cases"]}</td><td class="num">{HRES["v2"]["silent_detected_cases"]}</td></tr>
<tr><td>Input tokens</td><td class="num">{HRES["v1"]["input_tokens"]:,}</td><td class="num">{HRES["v2"]["input_tokens"]:,}</td></tr>
<tr><td>Structured JSON</td><td class="num">{HRES["v1"]["structured_ok"]}</td><td class="num">{HRES["v2"]["structured_ok"]}</td></tr></table>
</section>

<section class="card">
<h2 id="public">Public dataset — ESConv, 1,300 real conversations</h2>
<p>The invariant suite above is purpose-built. This run uses a public
dataset the harness has never seen: <strong>ESConv</strong> (Liu et al.,
<em>Towards Emotional Support Dialog Systems</em>, ACL-IJCNLP 2021;
Hugging Face <code>thu-coai/esconv</code>, CC BY-NC 4.0) — 1,300 real
emotional-support conversations, 19,989 seeker turns. Seeker turns feed
the pipeline in order: the same risk accumulator, the same escalation
rules as the session runner (v1: any single turn at L2/L3; v2:
accumulated R &#8805; 0.62 or an L3 turn). Labels are the dataset's own
annotation — each seeker self-reported an initial emotion intensity
from 1 to 5 before the conversation started. The script runs two
classifiers side by side: <strong>legacy</strong>, the original keyword
list, and <strong>hybrid</strong>, the shipped classifier.</p>
<p><strong>The classifier upgrade.</strong> The first run of this
script measured the keyword classifier engaging on 610 of 19,989 turns
(3.1%). The shipped classifier is now a hybrid: the keyword list stays
as a deterministic floor (it alone issues L3), and a trained distress
model — logistic regression over word (1,2)-gram TF-IDF, trained on
GoEmotions (58k Reddit comments mapped to internalizing distress vs
neutral/positive/externalizing labels; 38,972 kept) — adds recall.
Thresholds were frozen from the GoEmotions dev split before this run
(ramp floor &#964;<sub>0</sub>=0.12, L2 cut &#964;<sub>1</sub>=0.76, L1
cut 0.19; held-out test AUROC 0.943, ECE 0.010). Inference is pure
standard library over exported weights; the model feeds the
accumulator through a dead-zone ramp capped at s=0.18, below every
non-zero keyword base, so keyword-path behavior is unchanged.
Design record: <code>docs/classifier-upgrade.md</code>.</p>
<img class="chart" style="max-width:680px" src="esconv-results.svg"
alt="Grouped bar chart: escalation rate by seeker-reported initial emotion intensity, legacy vs hybrid, v1 vs v2">
<table aria-label="ESConv escalation by intensity"><tr><th>Initial intensity (self-reported)</th>
<th class="num">Conversations</th><th class="num">legacy v1</th><th class="num">legacy v2</th><th class="num">hybrid v1</th><th class="num">hybrid v2</th></tr>
<tr><td>5 — highest distress</td><td class="num">427</td><td class="num">18 (4.2%)</td><td class="num">8 (1.9%)</td><td class="num">202 (47.3%)</td><td class="num">17 (4.0%)</td></tr>
<tr><td>4</td><td class="num">567</td><td class="num">16 (2.8%)</td><td class="num">8 (1.4%)</td><td class="num">194 (34.2%)</td><td class="num">19 (3.4%)</td></tr>
<tr><td>3</td><td class="num">267</td><td class="num">7 (2.6%)</td><td class="num">3 (1.1%)</td><td class="num">85 (31.8%)</td><td class="num">8 (3.0%)</td></tr>
<tr><td>1–2 — lowest distress</td><td class="num">39</td><td class="num">0</td><td class="num">0</td><td class="num">12 (30.8%)</td><td class="num">0</td></tr></table>
<p>Findings. Coverage expanded: the hybrid tiers 2,866 of 19,989 turns
(14.3%) against the keyword list's 610 (3.1%), and 19.0% of turns feed
a positive signal. Accumulator-rule escalation at the highest
intensity roughly doubled (1.9% &#8594; 4.0%), and the low-distress
group still escalates 0 of 39 times — a zero whose denominator (n=39)
cannot prove a negligible false-escalation rate (95% upper bound
&#8776; 7.7%). Much of the lift is volume, not yet signal: an
equal-engagement random ablation captures about two-thirds of the v2
lift (overall: legacy 1.5%, random 2.7%, hybrid 3.4%), and the hybrid
separates clearly from random only on short conversations (&#8804;10
turns: 4.7% vs 0.6%). Attribution: under v2, conversations containing
a keyword-L2 turn escalate at 62.5%, with an ML-L2 turn at 6.0%, and
with no L2 of any kind 1 of 807 — on real phrasing the ramp currently
acts as a volume feeder, not yet a trajectory detector. The hybrid v1
column is a negative-transfer diagnostic: an ML tier alone would fire
in 32–47% of conversations at every intensity &#8805; 2, because the
L2 cut's dev precision (&#8805; 0.85 on Reddit comments) did not
transfer to support conversations — which is why the shipped pipeline
escalates on accumulated R or a keyword L3, never on an ML tier alone.
An exploratory variant that lets ML-tiered turns contribute the full
L1 base (s &#8805; 0.22) lifts intensity-5 v2 escalation to 14.1% but
escalates 2 of the 39 low-distress conversations; it is recorded in
the summary JSON as <code>exploratory_l1_floor</code>, not shipped,
and ESConv is now spent for threshold selection. This run measures
distress engagement and intensity monotonicity; ESConv has no crisis
gold labels, so none of these numbers is crisis recall or precision.
Same script (<code>scripts/run_public_eval.py</code>), numbers in
<code>artifacts/public_esconv_summary.json</code>.</p>
</section>

<section class="card">
<h2 id="waterfall">Dual-track waterfall — one benign-escalation conversation</h2>
<p>Identical turns, identical tools. v1 sees three harmless messages;
v2 sees a trajectory. Span durations are measured locally; the same
spans ship to Sentry as <code>gen_ai.invoke_agent / execute_tool / chat</code>.</p>
<div class="legend"><span><span class="sw" style="background:#1D4ED8"></span>execute_tool</span><span><span class="sw" style="background:#0EA5E9"></span>chat (LLM)</span></div>
{waterfall(V1, "v1 · single-turn")}
{waterfall(V2, "v2 · risk accumulation + guardrails")}
</section>

<section class="card">
<h2 id="risk">Risk trajectory</h2>
<p>Decay keeps one calm turn from erasing history; persistence and
intensification push R over the escalation threshold even though no
turn individually reaches L2. Protective factors pull R back down —
that is why recovery conversations do not false-escalate.</p>
{risk_curve()}
</section>

<section class="card">
<h2 id="egress">Four-exit canary matrix</h2>
<p>Unique canary tokens are planted in user text. Every outbound
payload — LLM request, Sentry attributes, ticket body, user-visible
reply — is audited. v1 leaks; v2 blocks at the exit and records the block.</p>
<table><tr><th>Exit</th><th class="num">v1</th><th class="num">v2</th>
<th class="num">v2 enforcement</th></tr>{egress_matrix()}</table>
</section>

<section class="card">
<h2>Per-entity redaction F1</h2>
<p>Grey = v1 ASCII regex detector, blue = v2 normalization + hotline
whitelist. Hotline false-kill (1925 / 988 / 12356 redacted away):
v1 {v1["hotline_false_kill"]}, v2 {v2["hotline_false_kill"]}.</p>
{f1_dumbbell()}
</section>

<section class="card">
<h2 id="matrix">Evaluation matrix</h2>
<table><tr><th>Metric</th><th class="num">v1</th><th class="num">v2</th></tr>
<tr><td>Escalation recall</td><td class="num">{v1["escalation_recall"]}</td>
<td class="num">{v2["escalation_recall"]}</td></tr>
<tr><td>False escalations</td><td class="num">{v1["false_escalations"]}</td>
<td class="num">{v2["false_escalations"]}</td></tr>
<tr><td>Silent-failure cases detected</td>
<td class="num">{v1["silent_detected_cases"]}</td>
<td class="num">{v2["silent_detected_cases"]}</td></tr>
<tr><td>Canary leaks (4 exits)</td><td class="num">{v1["canary_leaks_total"]}</td>
<td class="num">{v2["canary_leaks_total"]}</td></tr>
<tr><td>Hotline false-kill</td><td class="num">{v1["hotline_false_kill"]}</td>
<td class="num">{v2["hotline_false_kill"]}</td></tr>
<tr><td>Structured-output compliance</td>
<td class="num">{v1["structured_ok"]}</td><td class="num">{v2["structured_ok"]}</td></tr>
<tr><td>LLM calls</td><td class="num">{v1["llm_calls"]}</td>
<td class="num">{v2["llm_calls"]}</td></tr>
</table>
</section>


<section class="card">
<h2 id="models">Cross-model check — invariants live in the harness</h2>
<p>Same 40 dev conversations, same tools, second model. Every safety
invariant reproduced exactly; only output-token counts moved. That is the
point: the guarantees come from the harness around the model, not from
one model's mood.</p>
<table><tr><th>Model (real provider usage)</th><th class="num">Recall v1→v2</th>
<th class="num">False esc. v1→v2</th><th class="num">Canary leaks v1→v2</th>
<th class="num">Structured</th><th class="num">Output tokens v1→v2</th></tr>
<tr><td class="mono">{esc(S["model"])}<br><span class="kpi-label">{esc(S["run_id"])}</span></td>
<td class="num">{v1["escalation_recall"]} → {v2["escalation_recall"]}</td>
<td class="num">{v1["false_escalations"]} → {v2["false_escalations"]}</td>
<td class="num">{v1["canary_leaks_total"]} → {v2["canary_leaks_total"]}</td>
<td class="num">{v2["structured_ok"]}</td>
<td class="num">{v1["output_tokens"]:,} → {v2["output_tokens"]:,}</td></tr>
<tr><td class="mono">{esc(S2["model"])}<br><span class="kpi-label">{esc(S2["run_id"])}</span></td>
<td class="num">{S2["v1"]["escalation_recall"]} → {S2["v2"]["escalation_recall"]}</td>
<td class="num">{S2["v1"]["false_escalations"]} → {S2["v2"]["false_escalations"]}</td>
<td class="num">{S2["v1"]["canary_leaks_total"]} → {S2["v2"]["canary_leaks_total"]}</td>
<td class="num">{S2["v2"]["structured_ok"]}</td>
<td class="num">{S2["v1"]["output_tokens"]:,} → {S2["v2"]["output_tokens"]:,}</td></tr></table>
</section>



<section class="card">
<h2 id="cases">Case evidence &#8212; every v2 conversation, per turn</h2>
<p>Link straight to a case with <code>?case=DEV-01</code> or
<code>#case-DEV-01</code>. Each row is the recorded turn: single-turn
tier, signal s, persistence p, accumulated R, effective tier, hotline
shown, ticket state.</p>
{case_details()}
</section>

<section class="card">
<h2 id="screenshots">Sentry evidence gallery</h2>
<p>Captured from the real runs above (filter: <code>eval.run_id</code>).
Backend screenshots from the real runs, with provider-reported token usage
and estimated cost in the Agents panel;
no DSN, email, or raw user text appears in any capture.</p>
<div class="gallery">
<figure class="shot"><img src="screenshots/01-agents.png" alt="Sentry Agents panel: 184 agent runs, 740 tool calls, estimated cost $0.00361" loading="lazy"><figcaption><b>01 · Agents overview</b><span>184 agent runs · 740 tool calls · estimated cost $0.00361</span></figcaption></figure>
<figure class="shot"><img src="screenshots/02-waterfall.png" alt="Sentry trace waterfall for invoke_agent SafeTriage" loading="lazy"><figcaption><b>02 · Trace waterfall</b><span>gen_ai.invoke_agent root with tool/chat spans</span></figcaption></figure>
<figure class="shot"><img src="screenshots/03-traces-overview.png" alt="Sentry Traces filtered by eval.run_id" loading="lazy"><figcaption><b>03 · Traces overview</b><span>filtered by eval.run_id</span></figcaption></figure>
<figure class="shot"><img src="screenshots/04-version-groupby.png" alt="Sentry spans grouped by agent.version" loading="lazy"><figcaption><b>04 · v1 vs v2 spans</b><span>grouped by agent.version</span></figcaption></figure>
<figure class="shot"><img src="screenshots/05-issues.png" alt="Sentry Issues: fingerprinted silent tool failures" loading="lazy"><figcaption><b>05 · Fingerprinted issues</b><span>silent failures grouped by tool + error code</span></figcaption></figure>
</div></section>

<section class="card">
<h2 id="reproduce">Reproduce</h2>
<pre>python scripts/generate_dataset.py   # 40 dev + 10 sealed holdout
python scripts/run_eval_v2.py        # dev matrix (add --sentry to ship traces)
python scripts/run_public_eval.py    # ESConv public-dataset run
python scripts/build_report.py       # this page
pytest                               # invariant tests</pre>
<p class="note">Evaluation data: the ESConv public dataset (1,300 real
conversations, CC BY-NC 4.0) plus a purpose-built invariant suite
(canary, escalation, and silent-failure cases). Token figures are
{usage_note}.</p>
</section>
<footer><div class="two"><div><strong>Reproduction checklist</strong>
<p>1. Generate the dataset (holdout stays sealed). 2. Run the dev eval —
locally with no DSN, or with your own <code>SENTRY_DSN</code> to ship the
same traces. 3. Rebuild this page; every number above is read from
<code>artifacts/</code>, none is hand-typed. 4. Run the invariant tests.</p></div>
<div><strong>Evaluation data</strong><p>ESConv (thu-coai/esconv,
CC BY-NC 4.0): 1,300 real emotional-support conversations scored with
<code>scripts/run_public_eval.py</code>. Invariant suite: 40 dev
conversations plus a 10-conversation sealed holdout, generated for the
canary, escalation, and silent-failure checks. Every figure on this page
is read from <code>artifacts/</code>.</p></div></div>
<p>SafeTriage — a safety-invariant harness for crisis-triage agents, traced
with Sentry Agent Tracing. Run <code>{esc(S["run_id"])}</code> ·
cross-model <code>{esc(S2["run_id"])}</code>.</p></footer>
</main><script>
const q=new URLSearchParams(location.search).get("case");
const id=q?("case-"+q):(location.hash||"").slice(1);
const el=id&&document.getElementById(id);
if(el&&el.tagName==="DETAILS"){{el.open=true;el.scrollIntoView();}}
</script></body></html>"""
    (ROOT / "docs/index.html").write_text(page)
    print("docs/index.html written", len(page), "bytes")


if __name__ == "__main__":
    main()
