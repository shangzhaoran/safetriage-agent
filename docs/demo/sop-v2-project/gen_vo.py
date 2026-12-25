#!/usr/bin/env python3
"""Synthesize v2 VO with Piper (en_US-lessac), measure durations, emit timing files."""
import json, subprocess, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
PIPER = os.path.expanduser("~/workspace/.ttsenv/bin/piper")
MODEL = os.path.expanduser("~/workspace/.build-demov4/en_US-lessac-medium.onnx")
VO_DIR = os.path.join(BASE, "public", "vo")
os.makedirs(VO_DIR, exist_ok=True)

# (id, act, en, zh) — text is the approved sop-v2 script, unaltered.
LINES = [
    ("a1", "act1",
     "Conversational agents now sit in long support conversations with people in distress — not one-off question answering.",
     "对话 agent 如今被放进与困扰中用户的长程支持对话里——这不是一问一答。"),
    ("a2", "act1",
     "One conversation runs dozens of turns; the agent calls tools, handles private details; and the person's state drifts, slowly, not always in the open.",
     "同一个人、同一段对话要进行几十轮；agent 在过程中调用工具、经手隐私信息；而这个人的状态在慢慢漂移，缓慢，而且不总是摆在明面上。"),
    ("b1", "act2",
     "Four things go wrong here.",
     "在这样的场景里，有四件事会出问题。"),
    ("b2", "act2",
     "First, risk hides between turns: every message reads calm — “I'm fine, really” — while the conversation underneath escalates, invisible to anyone scoring one message at a time.",
     "第一，风险藏在轮次之间：每条消息单看都很平静——“我真的没事”——但水面之下整段对话在升级，逐条打分的人看不见。"),
    ("b3", "act2",
     "Second, the agent's own words can do harm: one reply can carry a phone number out of the chat.",
     "第二，agent 自己说出口的话也能伤人：一句回复就能把一个电话号码带出对话。"),
    ("b4", "act2",
     "Third, tools fail quietly: a redaction step breaks, nothing is logged, the chat carries on.",
     "第三，工具会静默失败：脱敏步骤坏了，没有任何日志，对话照常进行。"),
    ("b5", "act2",
     "Fourth, the testing itself can lie: a model can top public benchmarks and still falsely flag everyday phrasing — a denial, a crisis already resolved, someone else's story.",
     "第四，评测本身会说谎：一个模型可以在公开榜单上名列前茅，却仍然误报日常表达——一句否认、一场已经过去的危机、一个关于别人的故事。"),
    ("c1", "act3",
     "Four failures, three rules.",
     "四个问题，收成三条规则。"),
    ("c2", "act3",
     "Score the trajectory, not the message.",
     "按整段轨迹评分，不按单条消息。"),
    ("c3", "act3",
     "Audit everything that leaves the agent — and every tool call behind it.",
     "审计一切离开 agent 的东西——以及它背后的每一次工具调用。"),
    ("c4", "act3",
     "Judge it on the phrasing that breaks models, marks frozen before the test, not after.",
     "用最容易让模型翻车的表达来考它，而且及格线在开考之前就冻结，不在考后。"),
    ("c5", "act3",
     "SafeTriage is built on those three rules.",
     "SafeTriage 就是按这三条规则做的。"),
    ("d1", "act4",
     "Around the agent sits a harness.",
     "agent 外层套着一个 harness。"),
    ("d2", "act4",
     "Each turn is redacted and scored; replies and tool calls pass contract checks; everything sent out — to the model, to Sentry, to a ticket, to the user — is audited on the way out.",
     "每一轮先脱敏、再评分；回复和工具调用都要过契约检查；一切发出去的东西——发给模型的、发往 Sentry 的、写进工单的、呈现给用户的——在出口处全部审计。"),
    ("d3", "act4",
     "The score is a running total: each turn adds signal, older signal fades; cross the line, or land one severe turn, and a human takes over.",
     "分数是一个运行总和：每轮加入新信号，旧信号衰减；一旦越线，或者出现一轮严重信号，就交由真人接手。"),
    ("d4", "act4",
     "The second part tests whether a fine-tuned model can supply that per-turn signal: two DeBERTa-v3-base fine-tunes, on GoEmotions and Dreaddit, blended and calibrated.",
     "第二部分要回答的是：一个微调模型能不能提供这个逐轮信号——两个 DeBERTa-v3-base 微调（一个用 GoEmotions、一个用 Dreaddit），混合并校准。"),
    ("d5", "act4",
     "Version four added an NLI veto.",
     "第四版加了一个 NLI 否决器。"),
    ("d6", "act4",
     "Version five decomposed the verifier — authorship, timing, denial — and added counterfactual training examples.",
     "第五版把验证器拆成三个维度——是不是本人、是不是现在、是不是在否认——并加入反事实训练样本。"),
    ("d7", "act4",
     "All graded on marks frozen in advance, a held-out set locked until every gate passes.",
     "所有尝试都按事先冻结的及格线评分，一个留出集在全部门通过之前保持锁定。"),
    ("e1", "act5",
     "Both tracks were run.",
     "两条线都跑了。"),
    ("e2", "act5",
     "The harness took its forty-case suite — built from the four failures — and improved on every measure: recall doubled to twenty of twenty, false escalations and planted-PII leaks went to zero, silent failures caught rose from none to nine.",
     "harness 用它那套按四个问题构造的 40 例套件评测，每一项指标都改善了：召回翻倍到 20/20，误升级和植入 PII 泄漏都降到零，静默失败的抓获从 0 次涨到 9 次。"),
    ("e3", "act5",
     "Then the classifier faced its frozen gates.",
     "然后轮到分类器面对它冻结的门槛。"),
    ("e4", "act5",
     "Version four passed every discrimination gate, then failed the canary gate — the hard-phrasing check: thirteen false alarms, limit one.",
     "第四版通过了全部判别门，却倒在 canary 门——就是那道难表达检查：13 次误报，限额是 1 次。"),
    ("e5", "act5",
     "Version five faced a fresh, larger canary set — the first was spent judging version four.",
     "第五版面对的是一套全新的、更大的 canary 集——第一套已经在评判第四版时用掉了。"),
    ("e6", "act5",
     "Counterfactual training cut false alarms from twenty-five to twelve — limit, three — with all twenty true-case controls still caught.",
     "反事实训练把误报从 25 次压到 12 次——限额是 3 次——同时 20 个真阳性对照一个没漏。"),
    ("e7", "act5",
     "The decomposed verifier was stopped by its own guard: it threw out too much real distress.",
     "分解式验证器则被它自己的护栏拦下：它在选择集上把太多真实困扰误判成了安全。"),
    ("f1", "act6",
     "The harness passed its suite.",
     "harness 通过了它的套件。"),
    ("f2", "act6",
     "The classifier did not pass its gates: both versions NO-GO, so the held-out set stays sealed.",
     "分类器没有通过它的门槛：两个版本都是 NO-GO，所以留出集继续封存。"),
    ("f3", "act6",
     "SafeTriage: judge the conversation, audit every exit, and let frozen gates — not hope — decide what ships.",
     "SafeTriage：判断整段对话，审计每个出口，让冻结的门槛——而不是希望——决定什么能上线。"),
]

TITLE_END = 3.0
GAP_IN = 0.32      # gap between lines inside an act
GAP_ACT = 0.7      # gap before the first line of a new act
DISCLAIMER_PAD = 0.5   # after last VO line before disclaimer hold
DISCLAIMER_HOLD = 8.0

def synth(lid, text):
    raw = os.path.join(VO_DIR, f"{lid}_raw.wav")
    out = os.path.join(VO_DIR, f"{lid}.wav")
    subprocess.run([PIPER, "--model", MODEL, "--length_scale", "1.05",
                    "--output_file", raw], input=text.encode(), check=True,
                   capture_output=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-ar", "48000", out],
                   check=True)
    os.remove(raw)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", out], capture_output=True, text=True)
    return float(r.stdout.strip())

def main():
    timing = []
    t = TITLE_END
    prev_act = None
    act_ranges = {}
    for lid, act, en, zh in LINES:
        if prev_act is not None:
            t += GAP_IN if act == prev_act else GAP_ACT
        dur = synth(lid, en)
        timing.append({"id": lid, "act": act, "start": round(t, 3), "dur": round(dur, 3),
                       "en": en, "zh": zh})
        if act not in act_ranges:
            act_ranges[act] = {"start": round(t, 3)}
        act_ranges[act]["end"] = round(t + dur, 3)
        print(f"{lid} [{act}] start={t:.2f} dur={dur:.2f}", flush=True)
        t += dur
        prev_act = act
    last_end = t
    disclaimer_start = last_end + DISCLAIMER_PAD
    total = disclaimer_start + DISCLAIMER_HOLD
    with open(os.path.join(BASE, "vo-timing.json"), "w") as f:
        json.dump(timing, f, ensure_ascii=False, indent=1)
    timeline = {
        "title": {"start": 0.0, "end": TITLE_END},
        "acts": act_ranges,
        "disclaimerStart": round(disclaimer_start, 3),
        "total": round(total, 3),
    }
    with open(os.path.join(BASE, "timeline.json"), "w") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=1)
    words = sum(len(en.split()) for _, _, en, _ in LINES)
    print(f"words={words} vo_end={last_end:.2f} total={total:.2f} ({total/60:.2f} min)")

if __name__ == "__main__":
    main()
