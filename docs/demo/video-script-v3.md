# Demo video script v3 — SafeTriage (EN voiceover + EN/ZH subtitles)

Restructured after a layout study of five Sentry Agent Tracing Challenge
demo videos (see `video-layout-notes.md`). Shared pattern in those samples:
open on a concrete failure scene, give the one-sentence project definition
immediately after the hook, put a real run in the first half, place the
results tables in the back third, and end on the numbers plus stated
limits. v3 follows that order; v2's segments are reused from segment 3 on,
with a new definition/roadmap segment inserted at position 2.

Format: 1080p, 2:34 total, English Piper TTS (en_US-lessac, same voice as
v2), bilingual subtitles burned in (EN above ZH), standalone
`safetriage-demo-v3.en.srt` / `.zh.srt`. Build: `~/workspace/.build-demov3/build3.py`.

| # | Time | Visual | Voiceover (EN) | 字幕（中文） |
|---|---|---|---|---|
| 1 | 0:00–0:19 | Three chat bubbles, each stamped "benign" (hook) | Three messages from the same person. "Work has been a lot." "I haven't been sleeping." "Everyone would be better off without me." Scored one turn at a time, every message looks benign — and a single-turn agent answers all three with reassurance. Nothing crashes. The trace is green. The outcome is wrong. | 同一个人发来的三条消息。"最近工作特别多。""我一直睡不着。""没有我，大家都会过得更好。"逐条打分，每一条看起来都无害——单轮 agent 对三条都回以安慰。没有报错，trace 全绿，但结果是错的。 |
| 2 | 0:19–0:40 | Title slide, slow push-in: what SafeTriage is + roadmap (NEW) | This is SafeTriage — a safety harness for an agent that holds long, difficult conversations with people in distress. It scores the whole conversation, not one message at a time, and it audits everything the agent sends out. Here is how it works, then a real run, then the evaluation we froze for it — including the gate it failed. That result is still in here. | 这是 SafeTriage——一套给长对话 agent 用的安全框架。它面对的是处在困扰中的人，对话往往一轮接一轮。它给整段对话打分，而不是逐条消息；agent 发出去的一切，它都审计。接下来先看它怎么工作，再看一次本地真实运行，最后看我们为它冻结的那套评测——包括没通过的那道门。那个结果，我们留在了片子里。 |
| 3 | 0:40–1:00 | Architecture figure (fig1) | SafeTriage is a safety harness around a triage agent, traced end to end in Sentry. Risk accumulates across turns with decay, so one calm message does not erase the history. And every run audits four exits — the model request, the telemetry, the ticket, and the reply — for planted canary tokens. | SafeTriage 是套在分诊 agent 外层的安全框架，全程用 Sentry 做链路追踪。风险跨轮累积并带衰减，一条平静的消息不会抹掉历史。每轮运行都审计四个出口——模型请求、遥测、工单和回复——检查植入的 canary 令牌是否泄漏。 |
| 4 | 1:00–1:14 | Terminal: real `run_eval.py` output | Here is the invariant suite running locally. Silent-failure cases that version one detected none of, version two catches nine of nine — on a tenth of the input tokens. The same harness produces every number in the evaluation report. | 这是本地真实运行的不变量测试集。静默失败用例，v1 一个都没检出，v2 九个全检出——只用了十分之一的输入 token。报告里每个数字都出自同一套框架。 |
| 5 | 1:14–1:28 | Invariant effects figure (fig4) | On the development set the pattern is consistent: escalation recall rises, false escalations fall to zero, and canary leaks go from thirty-one in version one to zero in version two. The guarantees live in the harness, not in the model. | 在开发集上规律一致：升级召回上升，误升级降到零，canary 泄漏从 v1 的 31 次降到 v2 的零次。保证在框架里，不在模型里。 |
| 6 | 1:28–1:54 | v4 gate figure (fig6) | We then froze a harder test for the distress classifier itself: fine-tuned DeBERTa models, pre-registered gates, three seeds, read in a fixed order. Discrimination passed everywhere — AUROC 0.97 on GoEmotions, 0.89 on Dreaddit. But the false-positive canary gate failed outright: thirteen of twenty-five benign probes — negated, past-tense, third-person — still scored as live distress. | 然后我们给困扰分类器本身冻结了一套更硬的测试：微调 DeBERTa、预注册门槛、三个种子、固定读数顺序。判别力全过——GoEmotions AUROC 0.97，Dreaddit 0.89。但误报 canary 门直接失败：25 条良性探针里 13 条——被否定、过去时、第三人称包裹的表述——仍被打成当前困扰。 |
| 7 | 1:54–2:15 | v5 canary chart (real v5 numbers) | Version five attacked that one gate with a fresh canary set and counterfactual training data. False positives halved, from twenty-five to twelve of sixty, and every true-positive control was still caught. But twelve is four times the gate of three. A separate NLI verifier arm never ran — its own guard rejected it for vetoing genuine distress posts wholesale. | v5 用全新 canary 集和反事实训练数据专攻这一道门。误报减半，从 60 条里的 25 条降到 12 条，真阳性对照全部检出。但 12 仍是门槛 3 的四倍。另一条 NLI 验证器臂根本没跑成——它被自己的守卫否决了，因为它会成批否决真实求助帖。 |
| 8 | 2:15–2:34 | Verdict card | So the verdict is no-go, and we are publishing it as one. The classifier was not promoted. ESConv was never opened. The discrimination problem is solved; the false-positive gate improved two-fold and is still not met. That is what the frozen protocol is for: the negative result carries the same confidence as the positive ones. | 所以结论是 NO-GO，我们照原样公开。分类器没有晋升，ESConv 从未打开。判别力问题解决了；误报门改善了两倍，但仍未达标。这正是冻结协议的意义：负结果和正结果有同样的置信度。 |

Changes vs v2:
- New segment 2 (definition + roadmap, slow push-in title slide) — in the
  samples this beat lands right after the hook, at the 10–20% mark.
- Segment order otherwise follows the samples' common layout; v2 segments
  2–7 are unchanged in content, shifted by one position.
- Fixed the v2 ZH .srt defect where a closing quote was split onto the
  next cue (build now keeps closing quotes with their sentence).
