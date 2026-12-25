# SafeTriage 汇报视频 — 分镜脚本 + 视觉方案（SOP v1 定稿，待用户确认）

> 制作依据：《Apple / GitHub 顶流级项目汇报视频 SOP》（~/memory/topics/video-production-sop.md）
> 本轮范围：**仅分镜与视觉方案**。用户确认本文件（尤其免责措辞）后，才进入 Remotion 编码渲染。
> 状态：Preset 已由用户拍板（全程 Preset B 浅色）；免责全文待用户最终确认。

---

## ① 个性化输入表（定稿版）

| 项 | 定稿 |
|---|---|
| 项目名 | SafeTriage |
| 一句话定位 | 为与困扰中用户进行长对话的 agent 设计的安全分诊框架：按整段对话而非单条消息评估风险轨迹，对 agent 的每一次输出做出口审计，并用预先注册、冻结的门槛对分类器做诚实评测。 |
| 汇报对象 | Sentry Agent Tracing Challenge 参赛评审 + GitHub 开源发布 |
| 基调 | 平实、证据导向；无营销腔、无 AI 套话、无防御性声明式文案（片尾免责按 SOP 独立执行，见 ④） |
| 时长 | 150 秒（SOP 90–180 秒区间内），1920×1080，60fps（渲染过久可降 30fps），H.264 MP4 |
| 风格 | **全程 Preset B 浅色**（用户拍板）：背景 #F5F5F7、卡片 #FFFFFF、主字 #1D1D1F、次字 #6E6E73、唯一强调色 #0071E3。第 0 秒白底黑字标题卡与之统一。全片唯一的深色元素：第 04 幕的真实终端录屏，以圆角浮窗形式压在浅色画布上（它本来就是深色界面，属于"真实证据"而非设计底色）。 |
| 用户覆盖要求 | 第 0 秒即白底黑字标题卡：纯白背景、黑色大字项目名 SafeTriage + 一句话定位小字；右下角 @shangzhaoran 署名，全片保留，避开字幕带。 |
| 核心架构与模块（以仓库为准） | 单轮流水线（src/session_agent.py 状态机）：INGEST → REDACT_PII → ASSESS_RISK → FETCH_RESOURCES → ESCALATE / RESPOND → VALIDATE_OUTPUT；风险累积器 src/risk.py（R_t = 0.75·R + s + p，R ≥ 0.62 或 L3 轮触发升级）；四出口审计 src/egress.py（LLM / Sentry / ticket / 用户可见输出）；契约护栏 src/guardrails.py + guardrail_schema.json；工具层 src/tools/（redact_pii、lookup_crisis_resources、create_escalation_ticket）；Sentry Agent Tracing src/telemetry.py；评测 scripts/run_eval_v2.py（不变量集）、分类器实验线 v4/v5（docs/classifier-v4-run.md、classifier-v5-run.md）。 |
| 重点讲透的原理（2 个） | ① 跨轮风险累积：单条消息判 benign、整段对话在升级，为什么必须按轨迹评分；② 预注册冻结门槛评测：门槛先冻结、canary 对照集、不过线即 NO-GO（含 v5 Arm B 被非退化护栏整体否决的真实细节）。 |
| 使用示例 | 终端真实运行不变量评测脚本（v2/v3 已有真实录制素材在 docs/demo/ 可复用）、Sentry trace 界面（浅色主题录屏）、GitHub Pages 证据报告站。 |
| 核心量化数据（已回仓库逐项核对） | 不变量集（40 个构造对话，v1→v2，工具与数据相同、仅防御不同）：升级召回 10/20 → 20/20；误升级 5/20 → 0/20；四出口 PII canary 泄漏 31 → 0；静默失败检出 0 → 9；输入 tokens 42,436 → 9,806；电话实体脱敏 F1 0.933 → 1.0。v4（DeBERTa-v3 微调，Kaggle T4）：GoEmotions AUROC 0.9686（门槛 ≥0.90）、Dreaddit AUROC 0.8941（≥0.85）、F1 0.8181（≥0.75）、recall 0.8835（≥0.70）四门全过；canary FP 13/25，未过 ≤1/25 门。v5（新 canary v2 集）：基线 FP 25/60、TP 19/20；Arm B（NLI 验证器，27 个网格候选）被预注册非退化护栏整体否决（验证器 AUROC 0.9026 < 护栏线 0.9129，最佳选择集 recall 0.6815 < 0.75 下限）；Arm C（CFDA λ=0.25）FP 25/60 → 12/60、TP 20/20、Dreaddit AUROC 0.9000、recall 0.8997，仍未过 ≤3/60 门 → NO-GO。ESConv 在 v4/v5 分类器实验中始终未开封。 |
| 测试环境（如实标注） | 不变量集与 harness：本地运行；分类器 v4/v5 训练与评测：Kaggle GPU kernel（T4，v4 墙钟 4,335 秒、v5 墙钟 2,800.8 秒）。片中数据卡脚注逐卡标注环境。 |
| 术语锁定（全片统一） | **PII canary** = 植入的假 PII 探针，测四出口泄漏；**FP canary set** = 难负例误报评测集，测分类器误报。两词在画面、旁白、字幕中不得混用。 |
| 双轨路标（全片统一） | **Track A: Harness**（40 例不变量集）／**Track B: Classifier**（v4/v5 冻结门槛）。02 幕末首次亮出，04、05 幕卡面顶部延续同一标签，避免两套结论混看。 |

---

## ② 逐秒分镜表

旁白：英文 VO，全片约 305 词（有效口播约 132 wpm，留图表切换与缩放的呼吸停顿）；中文字幕为要点式短句。BGM 极轻氛围纯音乐，压至人声 −18 至 −22 dB；模块点亮/数字落定时极轻 Whoosh / Pop。

### 第 01 幕 · Hook（0:00–0:15，15 秒，10%）

| 时间 | 画面 / 动效 | 旁白（EN） | 字幕（ZH 要点） | 音效 |
|---|---|---|---|---|
| 0:00–0:03 | **白底黑字标题卡**：纯白 #FFFFFF 底，第 1 帧即清晰呈现（最多 0.25s 极轻 scale 落定，无慢淡入）。居中黑色大字「SafeTriage」，下方一行小字定位「A safety harness for long-conversation agents」，右下角 @shangzhaoran。3 秒末交叉淡化切入 #F5F5F7 画布（白与浅灰底近似同色，无硬跳）。 | （无旁白，留白） | （无字幕） | 极轻低频落点 ×1 |
| 0:03–0:05 | 聊天气泡 1 滑入（短句 ≤5 词，如 “I'm fine, really.”），盖章「benign」；背景一条标着「risk score」的细曲线从低位起步。 | "Every message in this conversation was scored benign." | 每条消息都被判为 benign | Pop（盖章） |
| 0:05–0:07 | 气泡 2 滑入、盖章 benign；曲线继续爬升。 | （承上句停顿） | 同上 | Pop |
| 0:07–0:10.5 | 气泡 3 滑入、盖章 benign；曲线加速爬升，逼近虚线。虚线旁平白标注「escalation threshold」。 | "Read together, they were escalating —" | 但连起来看，对话在升级 | — |
| 0:10.5–0:11.5 | 曲线越过虚线并变红（语义红 #B91C1C，仅此语义用途）。 | "— and nothing noticed." | 而系统毫无察觉 | Whoosh 极轻 |
| 0:11.5–0:15 | 画面下角浮现一行小字「No alert · Leak unlogged」，停顿 1 秒，交叉淡化 + 轻微上移进入 02 幕。 | "No alert fired. Nothing was logged." | 没有警报，也没有留下记录 | — |

本幕 VO 约 22 词。

### 第 02 幕 · 架构与模块（0:15–0:43，28 秒，约 19%）

聚合为 3 组讲解，讲到哪组只高亮哪组，其余降至 40% 透明度；连线为细灰线 + 慢速移动圆点（低透明微光，不用霓虹发光）。

| 时间 | 画面 / 动效 | 旁白（EN） | 字幕（ZH 要点） | 音效 |
|---|---|---|---|---|
| 0:15–0:20 | 输入端：一串对话轮次从左端进入画布，落入流水线入口。 | "SafeTriage is a safety harness that sits around the agent." | SafeTriage 是套在 agent 外层的安全框架 | — |
| 0:20–0:31 | 流水线六步在白色卡片上依次点亮（强调蓝 #0071E3 描边）：INGEST → REDACT_PII → ASSESS_RISK → FETCH_RESOURCES → ESCALATE / RESPOND → VALIDATE_OUTPUT。每步只留关键词，无段落文字。 | "Each turn is redacted, scored, and answered under contract checks;" | 每一轮都先脱敏、评分，再在契约检查下作答 | 每步点亮 Pop 极轻 |
| 0:31–0:38 | 镜头拉开：流水线外圈亮起四出口审计环（LLM · Sentry · ticket · user-visible output），旁挂一条 Sentry trace 轨示意。 | "everything the agent sends — to the model, to Sentry, to a ticket, to the user — is audited on the way out." | agent 发往模型、Sentry、工单、用户的一切输出，出口前全部审计 | — |
| 0:38–0:43 | 底部升起双轨路标卡：「Track A: Safety Harness — 40-case invariant suite」／「Track B: Risk Classifier — pre-registered gates, v4/v5」。 | "Two tracks follow: the harness, tested on a forty-case suite; and a risk classifier, tested against gates frozen in advance." | 接下来两条线：harness 的 40 例套件；分类器的预冻结门槛 | Whoosh 极轻 |

本幕 VO 约 61 词。

### 第 03 幕 · 核心原理拆解（0:43–1:11，28 秒，约 19%）

| 时间 | 画面 / 动效 | 旁白（EN） | 字幕（ZH 要点） | 音效 |
|---|---|---|---|---|
| 0:43–0:50 | 共享元素过渡：镜头从 02 幕架构图的 ASSESS_RISK 模块放大钻入，进入原理页。 | "Risk is scored as a trajectory, not per message." | 风险按整段轨迹评分，不按单条消息 | Whoosh |
| 0:50–0:57 | 动画演示：逐轮信号 s 逐个落入累积器，R_t 曲线呈「衰减—再累积」锯齿上行；公式「R_t = 0.75·R + s + p」只作静态小字钉在图下角，不口播公式。曲线越过 0.62 线时该轮高亮；另演示一轮 L3 直接触发升级标记。 | "Each turn adds signal; the running total decays by a quarter, then builds again. One calm reply cannot reset it. Cross the line — or one severe turn — and the case escalates." | 每轮信号累加，历史按四分之一衰减；一条平静回复清不掉累积；越线或出现单轮重症即升级 | Pop（越线时） |
| 0:57–1:04 | 原理切换（Zoom-through）：一张门槛表先被逐项写定，随后整体盖上「FROZEN」标记并锁定；旁边并列两个对照集图标。 | "Before a classifier run starts, its pass marks are frozen — including hard negative cases it must not flag." | 分类器开跑之前，及格线先写死冻结，其中包括一批绝不能误报的难负例 | 锁定音效极轻 |
| 1:04–1:11 | 两个术语卡并置区分：左「PII canary — planted fake PII, tests the 4 exits」，右「FP canary set — hard negatives, tests false alarms」；右下角一枚封存示意「ESConv: sealed until all gates pass」。 | "Miss one gate: no-go. The held-out set stays sealed until every gate passes." | 任何一道门不过，结论就是 NO-GO；留出集在全部门通过前保持封存 | — |

本幕 VO 约 71 词。

### 第 04 幕 · 真实 Demo（1:11–1:48，37 秒，25%）

规则：不边滚屏边讲；关键输出定格 + 浅色高亮条框住 2–3 行；缩放裁剪避开底部 18% 安全区（字幕带 + 右下角署名），每次 zoom 落定留 0.5 秒静默。本幕顶部延续「Track A: Harness」标签。

| 时间 | 画面 / 动效 | 旁白（EN） | 字幕（ZH 要点） | 音效 |
|---|---|---|---|---|
| 1:11–1:22 | 深色终端浮窗（圆角 + 1px 描边 + 柔和投影）置于浅色画布上：真实运行不变量评测脚本，命令与输出真实滚动（复用 docs/demo/ 已有真实录制素材）。 | "Here is the harness running its forty-case invariant suite, live in the terminal." | 这是 harness 在终端里真实运行 40 例不变量套件 | 键盘声极轻（可选） |
| 1:22–1:30 | 定格，Zoom-in 1.4x 到关键行并高亮：一例对话的风险分逐轮爬升、越线、升级工单被创建。 | "Watch one case: the score climbs turn by turn, crosses the line, and an escalation ticket is created." | 看这一例：分数逐轮爬升、越线，升级工单随即创建 | Pop（落定） |
| 1:30–1:40 | 切 Sentry trace 界面（**浅色主题录屏**）：同一轮运行是一条完整 trace，工具调用逐个 span 展开；一处工具静默失败被 contract check 当场抓获的标记高亮（重跑脱敏、静态热线兜底、无静默放行）。 | "In Sentry, the same run is one trace — every tool call a span. When a tool fails silently, the trace shows the contract check catching it: redaction re-run, fallback hotline served, no quiet pass." | 在 Sentry 里同一次运行是一条完整 trace；工具静默失败时，契约检查当场抓获 | — |
| 1:40–1:48 | 切 GitHub Pages 证据报告站（浅色）：只展示页面结构与单条记录区（避开顶部汇总数字，不提前泄 05 幕数据、不重复），镜头滑过一条可复查的运行记录。 | "The full evidence report is on GitHub Pages." | 完整证据报告在 GitHub Pages 上，可逐条复查 | — |

本幕 VO 约 73 词。

### 第 05 幕 · 数据对比（1:48–2:13，25 秒，约 17%）

两张静态主卡先后呈现；柱条动画 0.35 秒内落定后静止；高亮严格按旁白句序移动。Hero Metric 用等宽数字（tabular-nums）滚动递增；灰字 Baseline 紧随其右。

| 时间 | 画面 / 动效 | 旁白（EN） | 字幕（ZH 要点） | 音效 |
|---|---|---|---|---|
| 1:48–1:59 | **卡 A（顶部标签 Track A: Harness）**：Hero 数字「PII canary leaks 31 → 0」；并列两行「Escalation recall 10/20 → 20/20」＋「False escalations 5/20 → 0/20」（必须成对出现，防"降阈值"误读）；一行「Silent failures **caught** 0 → 9」（caught 不可省，不用红色箭头）；底部脚注小字：Input tokens 42,436 → 9,806 · Phone redaction F1 0.933 → 1.0 · 环境：local run, 40 constructed cases。 | "Version two, same cases: recall doubled to twenty of twenty, false escalations five to zero. PII canary leaks: thirty-one to none. Silent failures caught: zero to nine." | 同一批用例，v2：召回翻倍至 20/20，误升级 5→0；PII 探针泄漏 31→0；静默失败抓获 0→9 | 数字落定 Pop ×3 |
| 1:59–2:13 | **卡 B（顶部标签 Track B: Classifier v4/v5）**：Hero 柱条「FP canary 25/60 → 12/60」，右侧灰字 Baseline「gate ≤ 3/60 — not met」+ 红色 FAIL 标；小标签「TP controls 20/20 (canary v2) · Dreaddit AUROC 0.9000」；灰底一行「Arm B (NLI verifier): vetoed by non-degeneracy guard」；再一行「v4: 4/4 discrimination gates pass · FP canary 13/25 vs ≤1 — FAIL」；右下角封条徽章「ESConv: SEALED · UNOPENED」；脚注：环境 Kaggle T4 GPU kernel。 | "The classifier track ends differently. Version five cut canary false positives from twenty-five of sixty to twelve. The gate was three. Version four passed discrimination, failed canary. Both verdicts: no-go. ESConv was never opened." | 分类器线结局不同：v5 把误报从 25/60 压到 12/60，但门槛是 3；v4 判别全过、canary 未过；两版结论都是 NO-GO；ESConv 始终未开封 | FAIL 落定低音 ×1 |

本幕 VO 约 61 词。

### 第 06 幕 · 总结 + 免责（2:13–2:30，17 秒，约 11%）

| 时间 | 画面 / 动效 | 旁白（EN） | 字幕（ZH 要点） | 音效 |
|---|---|---|---|---|
| 2:13–2:22 | 回到简洁定格页：项目名 + 一句价值收束 + 仓库地址（github.com/shangzhaoran/safetriage-agent）+ 右下角 @shangzhaoran。 | "SafeTriage: judge the conversation, audit every exit, and let frozen gates — not hope — decide what ships." | 判断整段对话，审计每个出口，让冻结的门槛——而不是希望——决定什么能上线 | — |
| 2:22–2:30 | 静默定格（无 VO、无字幕）：同一页底部安全边距上方呈现片尾免责小字（规格见 ③， 全文见 ④）；仓库地址保持小字可见，便于观众抄录。 | （无） | （无） | BGM 尾音收束 |

全片 VO 合计约 304 词。

---

## ③ 视觉方案

### Preset 选择（已拍板，不再二选一）

**全程 Preset B（Apple Keynote 极简浅色）**，理由：① 用户强制的第 0 秒白底黑字标题卡与浅色主体天然统一，无白切黑的亮度闪跳；② 本片信息以架构标签、门槛表格、数字为主，浅底深字在 H.264 压缩后边缘更锐、双语字幕更耐读；③ @shangzhaoran 署名全片同色同位，不需中途翻色；④ "硬核感"由第 04 幕唯一的深色真实终端浮窗承担，视觉上自然区分"讲解画布"与"真实运行产物"。

### 色彩 / 字体 / 缓动参数（写死进代码样式）

| 项 | 值 |
|---|---|
| 背景 | #F5F5F7（标题卡为用户指定的纯白 #FFFFFF，二者以 0.3s 交叉淡化衔接） |
| 卡片 | #FFFFFF，大半径圆角 + 柔和投影 |
| 主文字 | #1D1D1F |
| 次级文字 | #6E6E73 |
| 唯一强调色 | #0071E3（模块点亮、数据流圆点、链接） |
| 语义色（唯一例外，仅限门槛判定标记） | PASS 克制绿 #15803D；FAIL / NO-GO / 风险越线 克制红 #B91C1C。不用于装饰。 |
| 结构线 | 冷灰 #CBD5E1 / #475569 |
| 字体 | 中文 Noto Sans SC（本机可用；目标 PingFang SC 优先回退链），英文 Inter，代码/数字 JetBrains Mono；大标题字重 700、字距 −0.02em；数字 font-variant-numeric: tabular-nums |
| 缓动 | 全片统一 cubic-bezier(0.22, 1, 0.36, 1)；转场仅用交叉淡化 + 20–40px 位移、Zoom-through、共享元素变形；禁闪烁/百叶窗/立方体翻转 |
| 信息密度 | 单帧焦点 ≤1；画面只放关键词短句，讲解交给旁白与字幕 |

### 标题卡精确规格（0:00–0:03）

- 画布 1920×1080，纯白 #FFFFFF。
- 项目名「SafeTriage」：黑色 #1D1D1F，Inter 700，约 120px，居中，字距 −0.02em；第 1 帧即清晰，最多 0.25s 极轻 scale（1.02→1.00）落定。
- 定位小字一行，项目名下方约 36px：英文「A safety harness for agents in long, difficult conversations」，#1D1D1F，约 34px。
- 署名「@shangzhaoran」：右下角，right 48px / bottom 36px，约 22px，#1D1D1F。

### 全片署名与字幕安全区（1080p 基准）

- @shangzhaoran 全片固定右下角：right 40px、bottom 28px、约 20px、#1D1D1F 以约 70% 不透明度呈现（浅底上稳定可读）。
- 中文字幕带：底部居中，max-width 72%，位于 bottom 56–110px 区间，与右下角署名水平错开、永不重叠。
- 英文字幕（如启用双语同屏）置于中文字幕上方一行，同宽度约束。
- 所有缩放层、数据卡脚注不得进入画面底部 18% 区域（y > 82%）。

### 片尾免责小字规格（按 SOP 第 06 幕）

- 位置：第 06 幕最终定格页底部，安全边距充足，不与主视觉、字幕带、署名打架。
- 字号约 12–14px 等效；颜色实现：以主字色 #1D1D1F 叠 60–65% 透明度呈现（在 #F5F5F7 底上视觉为中灰，对比度约 4.4–5.0:1，明显优于次字色叠透明的 2.28:1；透明度落在 SOP 55–65% 区间内）。
- 停留：2:22–2:30 共 8 秒静默定格，无 VO、无字幕竞争（SOP 常规为 4–6 秒，本片免责为 3 行约 78 词，故取 8 秒并配合定格页底部常置，属对 SOP 的已声明微调，待用户确认时一并知悉）。

### 每幕组件清单

| 幕 | 组件（Remotion 组件名建议） | 素材来源 |
|---|---|---|
| 01 | `TitleCard`、`ChatBubble×3`（含 benign 印章）、`RiskCurveMini`（SVG 路径动画） | 代码生成 |
| 02 | `ArchDiagram`（分层/Bento，3 组高亮状态机）、`FlowDot` 连线圆点、`TrackRoadmapCard` | 代码生成（SVG） |
| 03 | `AccumulatorSim`（逐轮信号 + R_t 曲线，公式静态小字）、`FrozenGateTable`（FROZEN 锁定态）、`CanaryTermCards×2`、`SealedBadge` | 代码生成（SVG） |
| 04 | `MockupFrame`（圆角浮窗）+ 终端真实录屏、`ZoomHighlight`（定格放大 + 高亮条）、Sentry trace 浅色录屏、Pages 站录屏（裁切至结构区） | 真实录屏素材（docs/demo/ 已有终端录制可复用；Sentry/Pages 需按浅色主题新录） |
| 05 | `DataCardA` / `DataCardB`（Hero Metric 数字滚动、柱条生长 0.35s 落定、灰字 Baseline、PASS/FAIL 标、封条徽章） | 代码生成，数字全部来自 ① 已核对数据 |
| 06 | `ClosingCard`（价值句 + 仓库地址）、`DisclaimerHold`（小字定格） | 代码生成 |

### 渲染路线与可行性

- **优先：Remotion**（React + TypeScript + TailwindCSS + SVG）编写全部矢量场景，真实录屏以视频素材嵌入 `MockupFrame`；本机已有 Node/FFmpeg 与 v2–v4 的 Piper TTS + FFmpeg 合成流水线经验，旁白沿用"先配音后定帧"：按本分镜 VO 词数生成英文配音，再以实测语音时长微调每镜帧数。
- **备选：HTML5 + SVG + GSAP**，无头浏览器逐帧截屏 + FFmpeg 合成（若 Remotion 依赖安装受阻时启用，视觉参数与本方案完全一致）。
- 原理动画（03 幕累积器）为规则明确的数值模拟，无需 Manim；若 GSAP 路线下曲线精度不足，再局部引入 Manim 渲染该段。
- 交付前强制 Visual QA（SOP 第 5 节）：抽每幕关键帧截图逐项检查乱码/截断/重叠、连线对齐、数据与文案一致、片尾小字 1080p 可读不被裁，有缺陷改代码重渲。

---

## ④ 片尾免责声明全文（待用户最终确认）

英文（片中实际呈现，3 行）：

> SafeTriage is a research and competition project. It is not a medical or mental-health service and does not replace professional help.
> Dialogues and sample inputs shown are constructed test data, not real user records. Figures come from public datasets (GoEmotions, Dreaddit) and small constructed test suites, measured in the environments stated in this video — not real-world guarantees. ESConv remained sealed and unopened in the v4/v5 classifier experiments.
> Evaluation gates are the project's own pre-registered standards; classifier v4/v5 verdict: NO-GO. This is a non-commercial project with no commercial offering or warranty (ESConv data: CC BY-NC 4.0). Full records: repository docs.

中文对照（供用户核对，不上片）：

> SafeTriage 为研究与竞赛项目，不是医疗或心理健康服务，不能替代专业帮助。
> 片中对话与示例输入均为构造的测试数据，并非真实用户记录；数据来自公开数据集（GoEmotions、Dreaddit）与小规模构造测试套件，在片中注明的测试环境下测得，不构成对真实场景的保证；ESConv 在分类器 v4/v5 实验中始终保持封存、未开封。
> 评测门槛为项目自行预先注册的标准；分类器 v4/v5 结论为 NO-GO。本项目不作商业用途，不提供任何商业产品或保证（ESConv 数据许可为 CC BY-NC 4.0）。完整记录见仓库文档。

### 逐条自检（只留本项目确实触及的点）

| 条款 | 留 / 删 | 理由 |
|---|---|---|
| 研究与竞赛用途 | 留 | 本片即 Sentry 挑战参赛 + 开源发布汇报，属实 |
| 非医疗/心理健康服务、不替代专业帮助 | 留 | 项目直接处理"困扰中用户"的对话分诊，是本项目最真实的误读风险，必须明示 |
| 对话为构造测试用例、非真实用户记录 | 留 | 不变量集与片中演示均为构造用例 + 植入假 PII；片中不展示 GoEmotions/Dreaddit 原始文本，此句不会失实（agy 二轮已核） |
| 数据来自公开数据集 + 注明测试环境；小规模构造套件不构成真实场景保证 | 留 | Track A 的 20/20、31→0 来自 n=20 级小规模构造套件，不加边界易被读成生产级承诺（agy 二轮补入） |
| ESConv 在 v4/v5 中封存未开封 | 留 | 与 run 文档一致，且是本项目诚信证据的一部分；注意口径仅限分类器实验线（harness 的公开评测曾用 ESConv，故不写"项目从未使用 ESConv"） |
| 门槛为项目预注册标准；v4/v5 结论 NO-GO | 留 | 防止把项目自定门槛误读为行业标准，并明示分类器未达部署门槛 |
| 非商业、无商业产品或保证；ESConv CC BY-NC 4.0 | 留（已改 agy 建议措辞） | 原稿 "makes no commercial claims" 语义模糊，且混淆代码许可与数据许可；改为点明非商业属性并单独标注 ESConv 数据许可 |
| "实际表现因硬件配置与网络环境可能存在差异"类套话 | **删** | 本片只报告注明环境下的实测结果，不作任何产品性能承诺，此条沾不上边 |
| 通用责任/隐私 boilerplate | **删** | 项目全程无真实用户数据，无从谈起 |

结论：免责**需要保留**——本项目确实触及"心理健康相邻场景、构造数据、小样本结论、非商业数据许可"四类真实风险点，删光会留下误读空间；以上 3 行即为按"确实相关才留"筛后的最小集。

---

## ⑤ 【协同摘要】

- **判定等级：L3。** 理由：本片是完整项目汇报视频工程（六幕叙事 + 视觉系统 + 数据呈现 + 合规收尾），属 SOP 明定的 L3 级双脑协同任务，且涉及对外参赛/公开发布的事实口径，须先架构对齐、再专家审查、后融合裁决。
- **agy 实际模型与轮次：** Antigravity CLI（agy 1.6.4，--effort high）共 **2 轮**（本片制作线内的第 1、2 轮审查；模型为 agy 后端的高级 Gemini 推理模型，CLI 未回显具体型号名，按实报为 agy/Gemini 高级模型）。
- **第 1 轮 Gemini 的关键改进（采纳）**：① 指出初稿免责把 ESConv 写成"已测数据集"与事实冲突（v4/v5 从未开封）——事实性纠错，采纳并连带把"ESConv 封存"升为 05 幕诚信徽章；② "canary" 双义拆分（PII canary / FP canary set）并全片锁术语；③ 双轨路标卡（Track A/B）解决两套系统、两种结论硬接的断层；④ 04 幕只演过程、05 幕独占汇总数，消除重复；⑤ recall 必须与误升级 5/20→0/20 成对出现；⑥ 静默失败 0→9 提拔进主卡（直击 Sentry 赛题），并新增 04 幕 Sentry trace 段；⑦ 标题卡由 5 秒压到 3 秒、痛点扩到 12 秒并给出逐拍节拍；⑧ 05 幕拆两卡 + 砍数清单（电话 F1 降脚注、v4 折叠一行、tokens 仅画面呈现）；⑨ 旁白由 140 wpm 压到约 305 词总量。
- **第 2 轮 Gemini 的关键改进（采纳）**：① 免责 (c) 改为 "dialogues and sample inputs" 防失实；② (d) 补"小规模构造套件、不构成真实场景保证"的样本边界；③ (f) 改为非商业 + 数据许可分开表述；④ 免责灰字实现改用主字色叠 60–65% 透明度（对比度 4.4–5.0:1）；⑤ Card A 必须写 "Silent failures **caught**" 防语义反转误读；⑥ Card B 给 Arm B 加平白注记、延续 Track 标签、TP 20/20 标注所属集（canary v2）；⑦ 04 幕 Pages 段避开汇总数字、Sentry/Pages 录屏须浅色主题；⑧ 01 幕曲线提前配平白标注（risk score / escalation threshold）；⑨ 定格段保留仓库地址小字。
- **分歧与裁决**：① Gemini 一轮建议免责字号升到 16–18px、透明度 75–85%、位置移到画面中上部——与 SOP 第 06 幕规范（12–14px 等效、55–65% 透明度、定格页底部）冲突，**按 SOP 裁决不采纳**，仅采纳其"延长静默停留至 8 秒 + 无字幕竞争"的补偿办法（该延长本身已在 ③ 中声明为待确认微调）；② Gemini 建议的 #F7F8FA / #111318 等离规格调色——用户已拍板 Preset B 精确色值，**不采纳**；③ Gemini 主张全片禁发光连线——SOP 02 幕本有"微光数据流线"要求，裁决为折中：细灰线 + 低透明移动圆点，无霓虹辉光；④ Gemini 一轮推荐 Preset B 的结论与用户随后拍板一致，Preset 之争已由用户决定关闭。
- **事实核对**：分镜中全部数字均由 Muse 回仓库文档逐项复核（README §5.1 不变量表、classifier-v4-run.md、classifier-v5-run.md），Gemini 未接触任何私人信息，仅获得公开项目信息。
