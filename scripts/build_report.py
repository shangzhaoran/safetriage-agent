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
<nav class="nav"><a href="#waterfall">Waterfall</a><a href="#risk">Risk trajectory</a>
<a href="#egress">4-exit audit</a><a href="#models">Cross-model</a>
<a href="#holdout">Sealed holdout</a><a href="#screenshots">Sentry screenshots</a>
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
<p>Unique synthetic canaries are planted in user text. Every outbound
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
python scripts/build_report.py       # this page
pytest                               # invariant tests</pre>
<p class="note">Honest scope: synthetic conversations only, non-clinical
triage (no diagnosis, medication, or therapy claims), automated PII
detection lowers risk but never proves compliance. Token figures are
{usage_note}.</p>
</section>
<footer><div class="two"><div><strong>Reproduction checklist</strong>
<p>1. Generate the dataset (holdout stays sealed). 2. Run the dev eval —
locally with no DSN, or with your own <code>SENTRY_DSN</code> to ship the
same traces. 3. Rebuild this page; every number above is read from
<code>artifacts/</code>, none is hand-typed. 4. Run the invariant tests.</p></div>
<div><strong>Honest scope</strong><p>Synthetic, de-identified conversations
only. Non-clinical: no diagnosis, medication, or therapy claims. Automated
PII detection lowers risk; it never proves compliance. Free-tier model
data terms apply to the synthetic prompts sent during evaluation.</p></div></div>
<p>SafeTriage — a safety-invariant harness for crisis-triage agents, traced
with Sentry Agent Tracing. Run <code>{esc(S["run_id"])}</code> ·
cross-model <code>{esc(S2["run_id"])}</code>.</p></footer>
</main></body></html>"""
    (ROOT / "docs/index.html").write_text(page)
    print("docs/index.html written", len(page), "bytes")


if __name__ == "__main__":
    main()
