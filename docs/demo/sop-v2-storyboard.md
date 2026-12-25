# SafeTriage 汇报视频 — 分镜脚本 + 视觉方案（SOP v2 · 叙事重写版，待用户确认）

> 本轮范围：**只交脚本，不渲染。** 用户确认旁白稿后才进入编码渲染。
> 重写原因（用户原话）：「应该说一些，在什么背景、什么问题下会出现哪些问题，所以我们的项目面对某些痛点，用哪些模型、那些架构、那些方法来解决这些问题；目前版本的逻辑很奇怪，而且语句上下文没有联系。」
> v1（sop-v1-storyboard.md）的问题：开场直接甩失败场景，没有背景；架构、原理、数据各讲各的，幕与幕之间没有因果衔接。v2 改为一条因果链：**背景 → 问题浮现 → 痛点收束 → 解法（逐项对痛点）→ 证据 → 裁决**。
> 视觉沿用 v1 已定稿方案（Preset B 全程浅色、0 秒白底黑字标题卡、@shangzhaoran 右下角、免责全文沿用已批准版一字不改）；幕内顺序与内容按新主线调整，详见 ③。

---

## ① 完整旁白稿（英文为准，附中文对照）

全片英文 VO 共约 469 词。衔接句（承上启下）在稿中以 **【衔接】** 标出，渲染时不得删改这些句子——它们是这次重写要解决的核心问题。

### 第 0 幕 · 标题卡（0:00–0:03，无旁白）

白底黑字标题卡（规格同 v1）：SafeTriage + 一句话定位小字，右下角 @shangzhaoran。静默 3 秒。

### 第 1 幕 · 背景（0:03–0:21，约 41 词）

**EN:**
> Conversational agents now sit in long support conversations with people in distress — not one-off question answering. One conversation runs dozens of turns; the agent calls tools, handles private details; and the person's state drifts, slowly, not always in the open.

**ZH 对照：**
> 对话 agent 如今被放进与困扰中用户的长程支持对话里——这不是一问一答。同一个人、同一段对话要进行几十轮；agent 在过程中调用工具、经手隐私信息；而这个人的状态在慢慢漂移，缓慢，而且不总是摆在明面上。

### 第 2 幕 · 问题浮现（0:21–1:02，约 95 词）

**EN:**
> **【衔接】** Four things go wrong here. First, risk hides between turns: every message reads calm — "I'm fine, really" — while the conversation underneath escalates, invisible to anyone scoring one message at a time. Second, the agent's own words can do harm: one reply can carry a phone number out of the chat. Third, tools fail quietly: a redaction step breaks, nothing is logged, the chat carries on. Fourth, the testing itself can lie: a model can top public benchmarks and still falsely flag everyday phrasing — a denial, a crisis already resolved, someone else's story.

**ZH 对照：**
> 在这样的场景里，有四件事会出问题。第一，风险藏在轮次之间：每条消息单看都很平静——"我真的没事"——但水面之下整段对话在升级，逐条打分的人看不见。第二，agent 自己说出口的话也能伤人：一句回复就能把一个电话号码带出对话。第三，工具会静默失败：脱敏步骤坏了，没有任何日志，对话照常进行。第四，评测本身会说谎：一个模型可以在公开榜单上名列前茅，却仍然误报日常表达——一句否认、一场已经过去的危机、一个关于别人的故事。

（四个小场景分别对应：a 逐条判断漏升级；b 输出泄密；c 工具静默失败；d 评测自欺——公开指标好看 ≠ 在真实表达分布上安全。d 是"第二层失败"：前三类是运行时出的问题，d 是"你用来测第一类问题的尺子本身不可靠"，第 3 幕第三条规则、第 4/5 幕整条分类器线都由它引出。）

### 第 3 幕 · 痛点收束（1:02–1:21，约 45 词）

**EN:**
> **【衔接】** Four failures, three rules. Score the trajectory, not the message. Audit everything that leaves the agent — and every tool call behind it. Judge it on the phrasing that breaks models, marks frozen before the test, not after. **【衔接】** SafeTriage is built on those three rules.

**ZH 对照：**
> 四个问题，收成三条规则。按整段轨迹评分，不按单条消息。审计一切离开 agent 的东西——以及它背后的每一次工具调用。用最容易让模型翻车的表达来考它，而且及格线在开考之前就冻结，不在考后。SafeTriage 就是按这三条规则做的。

### 第 4 幕 · 解法：架构 / 方法 / 模型（1:21–2:15，约 126 词）

**EN:**
> Around the agent sits a harness. Each turn is redacted and scored; replies and tool calls pass contract checks; everything sent out — to the model, to Sentry, to a ticket, to the user — is audited on the way out. The score is a running total: each turn adds signal, older signal fades; cross the line, or land one severe turn, and a human takes over. **【衔接】** The second part tests whether a fine-tuned model can supply that per-turn signal: two DeBERTa-v3-base fine-tunes, on GoEmotions and Dreaddit, blended and calibrated. Version four added an NLI veto. Version five decomposed the verifier — authorship, timing, denial — and added counterfactual training examples. All graded on marks frozen in advance, a held-out set locked until every gate passes.

**ZH 对照：**
> agent 外层套着一个 harness。每一轮先脱敏、再评分；回复和工具调用都要过契约检查；一切发出去的东西——发给模型的、发往 Sentry 的、写进工单的、呈现给用户的——在出口处全部审计。分数是一个运行总和：每轮加入新信号，旧信号衰减；一旦越线，或者出现一轮严重信号，就交由真人接手。第二部分要回答的是：一个微调模型能不能提供这个逐轮信号——两个 DeBERTa-v3-base 微调（一个用 GoEmotions、一个用 Dreaddit），混合并校准。第四版加了一个 NLI 否决器；第五版把验证器拆成三个维度——是不是本人、是不是现在、是不是在否认——并加入反事实训练样本。所有尝试都按事先冻结的及格线评分，一个留出集在全部门通过之前保持锁定。

（模型细节口径全部回仓库核对，见 ④ 对应表注脚：基座、双微调与混合权重、Platt 校准、NLI 模型名、三维验证器公式、CFDA 做法——画面标签呈现，旁白只讲主干。）

### 第 5 幕 · 证据（2:15–3:08，约 123 词）

**EN:**
> **【衔接】** Both tracks were run. The harness took its forty-case suite — built from the four failures — and improved on every measure: recall doubled to twenty of twenty, false escalations and planted-PII leaks went to zero, silent failures caught rose from none to nine. **【衔接】** Then the classifier faced its frozen gates. Version four passed every discrimination gate, then failed the canary gate — the hard-phrasing check: thirteen false alarms, limit one. Version five faced a fresh, larger canary set — **【衔接】** the first was spent judging version four. Counterfactual training cut false alarms from twenty-five to twelve — limit, three — with all twenty true-case controls still caught. The decomposed verifier was stopped by its own guard: it threw out too much real distress.

**ZH 对照：**
> 两条线都跑了。harness 用它那套按四个问题构造的 40 例套件评测，每一项指标都改善了：召回翻倍到 20/20，误升级和植入 PII 泄漏都降到零，静默失败的抓获从 0 次涨到 9 次。然后轮到分类器面对它冻结的门槛。第四版通过了全部判别门，却倒在 canary 门——就是那道难表达检查：13 次误报，限额是 1 次。第五版面对的是一套全新的、更大的 canary 集——第一套已经在评判第四版时用掉了。反事实训练把误报从 25 次压到 12 次——限额是 3 次——同时 20 个真阳性对照一个没漏。分解式验证器则被它自己的护栏拦下：它在选择集上把太多真实困扰误判成了安全。

（精确分数口径与 v1 一致并回 run 文档复核：召回 10/20→20/20、误升级 5/20→0/20、PII canary 泄漏 31→0、静默失败抓获 0→9 由画面数据卡呈现精确分数，旁白讲增量；v4 canary 13/25 对 ≤1、v5 25/60→12/60 对 ≤3/60 同理由卡 B 呈现。）

### 第 6 幕 · 裁决与收尾（3:08–3:25 旁白 + 3:25–3:33 静默免责定格，约 39 词）

**EN:**
> The harness passed its suite. The classifier did not pass its gates: both versions NO-GO, **【衔接】** so the held-out set stays sealed. SafeTriage: judge the conversation, audit every exit, and let frozen gates — not hope — decide what ships.

**ZH 对照：**
> harness 通过了它的套件。分类器没有通过它的门槛：两个版本都是 NO-GO，所以留出集继续封存。SafeTriage：判断整段对话，审计每个出口，让冻结的门槛——而不是希望——决定什么能上线。

随后 8 秒静默定格呈现片尾免责小字（已批准全文，见 ⑤，一字不改）。

### 时长说明（重要，待用户拍板）

- 本稿 469 词，按英文 140 词/分估算：口播约 201 秒 + 标题卡 3 秒 + 免责定格 8 秒 ≈ **3:32**；实际 TTS 语速（Piper lessac）通常快于 140 wpm，渲染时按实测配音反推帧数，预计落在 **3:05–3:30**。
- 这比 v1 的 2:30 长。原因正是用户这次的要求：背景、四类问题、三条规则、模型/架构/方法逐项对应、双轨证据——全部要讲出口，v1 的 150 秒是靠跳过背景与问题、只报结论才装下的。
- SOP 本身允许 90–180 秒；本稿仍会超出上限约 30 秒。**若用户坚持压回约 2:30，压缩方案如下（内容不丢、改由画面承载）**：① 第 2 幕四个场景只口播 a、c，b、d 改为画面短剧 + 一句带过（省约 35 词）；② 第 5 幕 harness 四项指标只口播召回与泄漏两项，其余两项只上数据卡（省约 20 词）；③ 第 4 幕 v4/v5 方法各压成半句（省约 20 词）。三项合计省约 75 词，配合语速可回到约 2:45–2:55；要到 2:30 还需再砍第 1 幕背景的一句和第 5 幕 v4 细节。**默认按全稿制作，等用户一句话再压。**

---

## ② 逐幕分镜表

时间按 140 wpm 估算（渲染时以实测配音时长为准）。视觉系统与 v1 ③ 完全一致（Preset B、缓动、字体、安全区、署名规格），此处只列每幕画面要点与相对 v1 的变化。

| 幕 | 时间 | 画面要点 | 相对 v1 的变化 |
|---|---|---|---|
| 0 标题卡 | 0:00–0:03 | 纯白 #FFFFFF，黑字 SafeTriage + 定位小字，右下角 @shangzhaoran，静默 | 不变 |
| 1 背景 | 0:03–0:21 | 一段长对话的时间轴在浅色画布上展开：几十轮气泡依次累积；旁侧三个小图标依次亮起——工具调用、隐私字段、状态曲线缓慢漂移 | **新增幕**。v1 没有背景，直接进钩子；本幕把"谁在用、用在哪、和普通聊天机器人有何不同"讲清，并为第 2 幕四类问题逐一埋点（工具→c，隐私→b，漂移→a，自动评分→d） |
| 2 问题浮现 | 0:21–1:02 | 四个小场景依次上演，每个场景右上角标号 ①②③④ 并留驻为缩略卡：a 三气泡逐个盖 benign 章而轨迹曲线越线（v1 的开场钩子降为本幕例子 a）；b 一条回复里电话号码实体被高亮带出；c 一个工具节点变灰失败、无日志标记；d 榜单柱状图旁边，一句 "I don't feel that way anymore" 被误报标红 | **新增幕**。失败场景不再当开场钩子，而是"问题浮现"的一个具体例子 |
| 3 痛点收束 | 1:02–1:21 | 第 2 幕四张缩略卡收拢， morph 成三张规则卡：「Score the trajectory」「Audit every exit — and every tool call」「Frozen marks, hard phrasing」（①②→规则一；③＋c→规则二；④→规则三的映射以细线标出） | 新增收束拍。明确"SafeTriage 就是针对这三条做的" |
| 4 解法 | 1:21–2:15 | 上半：架构流水线六步点亮（INGEST→REDACT_PII→ASSESS_RISK→FETCH_RESOURCES→ESCALATE/RESPOND→VALIDATE_OUTPUT，标签承载）+ 累积器动画（R_t 衰减—再累积、越线/L3 直触）+ 四出口审计环 + Sentry trace 轨；下半：双轨路标卡亮起分类器线——基座卡「DeBERTa-v3-base ×2 fine-tunes（GoEmotions / Dreaddit），blend 0.6/0.4，Platt calibrated」→ v4 卡「NLI veto（DeBERTa-v3-base-mnli-fever-anli）」→ v5 卡「Decomposed NLI verifier（authorship × timing × denial）＋ CFDA」；右下角封存徽章「ESConv: sealed until all gates pass」 | 架构与模型在同一幕内按"先治运行时、再答信号从哪来"顺序出现；模型名与做法全部上卡，旁白讲主干 |
| 5 证据 | 2:15–3:08 | 前段真实素材：终端真跑 40 例套件定格放大 → Sentry trace 抓静默失败（同 v1 第 04 幕素材与规则）；后段两张数据卡（同 v1 卡 A/卡 B 的数字与标注）：卡 A 精确分数 10/20→20/20、5/20→0/20、31→0、0→9；卡 B FP canary 13/25 vs ≤1 FAIL、25/60→12/60 vs ≤3/60 FAIL、TP 20/20、Arm B guard-vetoed 注记、ESConv SEALED 徽章；脚注环境（本地 / Kaggle T4） | Demo 与数据合并为一幕"证据"，先眼见为实再上数字；数字口径与 v1 完全一致 |
| 6 裁决 | 3:08–3:33 | 定格页：双轨结论两行（Track A: suite passed ／ Track B: NO-GO ×2）→ 价值句 + 仓库地址 → 底部免责小字静默定格 8 秒 | 裁决先于价值句；免责规格同 v1 |

---

## ③ 视觉方案（沿用 v1 定稿，仅列差异）

- **不变**：全程 Preset B（背景 #F5F5F7、卡片 #FFFFFF、主字 #1D1D1F、次字 #6E6E73、强调 #0071E3；语义色仅 PASS #15803D / FAIL #B91C1C）；标题卡规格；@shangzhaoran 全片右下角（避字幕带）；字幕安全区（底部 18%）；缓动 cubic-bezier(0.22,1,0.36,1)；数字 tabular-nums；片尾免责小字规格（12–14px 等效、主字色叠 60–65% 透明度、定格页底部、8 秒）；渲染路线（Remotion 优先，HTML+GSAP 备选）；Visual QA 强制项。
- **新增组件**：`BackgroundTimeline`（第 1 幕长对话时间轴 + 工具/隐私/漂移三图标）、`FailureVignettes×4`（第 2 幕四场景，含原 `ChatBubble×3`+`RiskCurveMini` 复用为例子 a）、`RuleCards×3`（第 3 幕，含四问题→三规则映射细线）、`ClassifierCards×3`（第 4 幕基座/v4/v5 方法卡）。
- **删除/降级**：v1 第 01 幕的独立 Hook 结构取消（钩子场景降为第 2 幕例子 a）；v1 第 03 幕的术语区分卡（PII canary / FP canary set）并入第 4 幕分类器卡与第 5 幕卡 B 注记，不再单独成段——术语仍全片锁定，不得混用。

---

## ④ 痛点 ↔ 解法对应表（模型/架构/方法逐项核对版）

| # | 痛点（来自第 2 幕问题） | 解法 | 具体做法（已回仓库核对） | 证据（第 5 幕） |
|---|---|---|---|---|
| 1 | 风险藏在多轮累积里，逐条判断看不见（问题 a） | **架构**：轨迹风险评分 | 状态机流水线每轮执行 ASSESS_RISK；累积器 R_t = 0.75·R + s + p（旧信号衰减 25%、新信号与惩罚项累加），R ≥ 0.62 或单轮 L3 信号直接触发升级转人工（src/risk.py、src/session_agent.py） | 升级召回 10/20 → 20/20；误升级 5/20 → 0/20（同批 40 例、v1→v2 仅防御不同） |
| 2 | agent 的输出本身能伤人、泄密（问题 b）；工具静默失败无人察觉（问题 c） | **架构**：四出口审计 + 契约护栏 + 全链路 trace | 一切出口（LLM / Sentry / 工单 / 用户可见输出）在发出前经 src/egress.py 审计；src/guardrails.py 契约检查工具调用，失败即重跑脱敏/静态资源兜底、不静默放行；全程一条 Sentry trace（src/telemetry.py） | PII canary（植入假 PII 探针）泄漏 31 → 0；静默失败抓获 0 → 9；电话实体脱敏 F1 0.933 → 1.0（画面脚注） |
| 3 | 评测自欺：公开指标好看 ≠ 真实表达分布上安全（问题 d） | **方法**：预注册冻结门槛 + canary 对照集 + 留出集封存 | 门槛与裁决顺序在开跑前写死冻结（v4/v5 plan 文档）；两类 canary 严格区分——PII canary 测出口泄漏、FP canary set 是专测误报的难负例集（否定/已解决的过去时/第三人称等构造）；ESConv 留出集在全部门通过前不打开（代码门控） | 见下两行模型线结果；ESConv 在 v4/v5 始终未开封（esconv.opened=false） |
| 3a | 同上——需要一个能提供逐轮风险信号的模型 | **模型**：DeBERTa-v3-base 双微调 | 基座 microsoft DeBERTa-v3-base（FP32）；两个独立微调 M_G（GoEmotions，len 128）/ M_D（Dreaddit，len 256），在 prior-shifted logit 空间按 0.6/0.4 混合；各自 Platt 校准；阈值在 selection 半区按冻结规则定；3 个种子（101/202/303）全流水线、中位种子裁决；Kaggle T4 训练 | v4：GoEmotions AUROC 0.9686、Dreaddit AUROC 0.8941、F1 0.8181、recall 0.8835——四项判别门全过；但 canary FP 13/25，未过 ≤1/25 门 |
| 3b | 同上——判别达标后，误报压不下去（否定/过去时/第三人称） | **模型**：v4 NLI 否决 → v5 分解式 NLI 验证器 + CFDA | NLI 模型 MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli（冻结、零样本）。v4 Arm B：单假设 contra_veto（选中 t_veto=0.5），canary 与基线相同 13/25，未泛化。v5 Arm B：三原子假设验证器（H_auth 本人 / H_now 正在发生 / H_deny 明确否认），v = e_auth·e_now·(1−e_deny)，27 个网格候选全被预注册非退化护栏否决（验证器 AUROC 0.9026 < 护栏线 0.9129；最佳 recall 0.6815 < 0.75 下限）——该臂按预注册记为"不存在"，未事后修补。v5 Arm C：CFDA 反事实数据增强（对训练正例做否定/过去已解决/第三人称三类翻转 + 匹配对照，633 组三元组，λ=0.25 按 fallback 规则选定） | v5 Arm C：canary v2 FP 25/60 → 12/60、TP 对照 20/20、Dreaddit AUROC 0.9000 / recall 0.8997，仍未过 ≤3/60 门与单类 ≤1 门 → **NO-GO**；按预注册 STOP 条款，无新公开标注数据集则不开 v6 |

> 术语锁定（同 v1）：**PII canary** = 植入的假 PII 探针，测四出口泄漏；**FP canary set** = 难负例误报评测集，测分类器误报。两词在画面、旁白、字幕中不得混用。
> 双轨口径（同 v1）：**Track A: Harness**（确定性框架，40 例不变量集，通过）／**Track B: Classifier**（实验线，冻结门槛，两版 NO-GO）。裁决时必须分开说，禁止把 harness 的通过与分类器的 NO-GO 混成一个结论。

---

## ⑤ 片尾免责声明全文（沿用已批准版，一字不改）

英文（片中实际呈现，3 行）：

> SafeTriage is a research and competition project. It is not a medical or mental-health service and does not replace professional help.
> Dialogues and sample inputs shown are constructed test data, not real user records. Figures come from public datasets (GoEmotions, Dreaddit) and small constructed test suites, measured in the environments stated in this video — not real-world guarantees. ESConv remained sealed and unopened in the v4/v5 classifier experiments.
> Evaluation gates are the project's own pre-registered standards; classifier v4/v5 verdict: NO-GO. This is a non-commercial project with no commercial offering or warranty (ESConv data: CC BY-NC 4.0). Full records: repository docs.

中文对照（供核对，不上片）：

> SafeTriage 为研究与竞赛项目，不是医疗或心理健康服务，不能替代专业帮助。
> 片中对话与示例输入均为构造的测试数据，并非真实用户记录；数据来自公开数据集（GoEmotions、Dreaddit）与小规模构造测试套件，在片中注明的测试环境下测得，不构成对真实场景的保证；ESConv 在分类器 v4/v5 实验中始终保持封存、未开封。
> 评测门槛为项目自行预先注册的标准；分类器 v4/v5 结论为 NO-GO。本项目不作商业用途，不提供任何商业产品或保证（ESConv 数据许可为 CC BY-NC 4.0）。完整记录见仓库文档。

呈现规格同 v1 ③（12–14px 等效、主字色叠 60–65% 透明度、定格页底部、静默 8 秒、无字幕竞争）。

---

## ⑥ 【协同摘要】

- **判定等级：L3。** 理由：项目汇报视频的叙事结构重写，属 SOP 明定的 L3 双脑协同；本轮只产脚本与分镜、不渲染，确认权在用户。
- **agy 实际模型与轮次：** Antigravity CLI（agy，--effort high）共 **2 轮**（本重写轮次的第 1、2 轮；模型为 agy 后端的高级 Gemini 推理模型，CLI 未回显具体型号名，按实报为 agy/Gemini 高级模型）。只给 agy 公开项目信息与用户批评原文（译文），未给任何私人信息。
- **第 1 轮 Gemini 的关键意见与裁决：** 共 8 处断层指认，**采纳 7 处**：① 静默失败（问题 c）在"三条规则"收束里丢失——采纳，规则二扩为"出口 + 工具调用"；② 第 1 幕只铺垫了问题 a——采纳，背景幕补入工具/隐私/自动评分三要素，为 b、c、d 逐一埋点；③ 分类器线与累积器没接上——采纳，新增衔接句"第二部分要回答的是：微调模型能否提供逐轮信号"；④ canary 集 25→60 的分母跳变没交代——采纳，旁白补"第一套已在评判 v4 时用掉"（与 run 文档"canary v1 已消耗、v5 须用新集"的预注册事实一致）；⑤ ESConv 封存因果放反——采纳，改为 NO-GO 的后果句（"so the held-out set stays sealed"）；⑥ harness 通过与分类器 NO-GO 必须分开说——采纳，第 6 幕先分述双轨再收束；⑦ 问题 d 保留在问题幕、但标为"第二层失败"（评测之失败，而非运行时之失败）——采纳。**部分采纳 1 处**：其时长再平衡建议（全片压回 150 秒、细节移画面）——细节移画面采纳（流水线步名、混合权重、精确分数上卡），但 150 秒总长未强行执行，理由与压缩方案见 ① 时长说明，等用户拍板。
- **第 2 轮 Gemini 的关键意见与裁决（逐句连贯性审查）：** **采纳**：① "fire on" 改 "falsely flag"（防歧义）；② 第三条规则补"用最容易让模型翻车的表达来考它"，与问题 d 显式挂钩；③ 累积器补"旧信号衰减（older signal fades）"消除"为什么衰减"的疑问；④ v4/v5 方法句补共同动机"都在攻表达问题"；⑤ canary 门首次出现加平白注记"the hard-phrasing check"；⑥ "spent" 改为说清"已在评判 v4 时用掉"；⑦ v5 数据句语序修正（"限额 3"紧贴误报数，不再误挂到真阳性对照上）；⑧ 验证器被拦补足"在选择集上"与"没等到面对 canary 集"，消除"没跑怎么会误判"的疑问；⑨ 留出集在第 4 幕先引入，第 6 幕的"继续封存"才有前文。**不采纳 1 处**：删除结尾"— not hope —"——该句为 v1 已由用户确认的收束句，本轮批评针对逻辑与衔接、未指向此句，保留原样并在此标注，用户如不喜欢可一句话删。
- **事实核对：** 旁白与对应表中全部模型名、方法名与数字均由 Muse 回仓库逐项复核：docs/classifier-v4-run.md（基座 DeBERTa-v3-base、双微调与 0.6/0.4 混合、Platt 校准、3 种子中位裁决、四门数值、canary 13/25、NLI contra_veto 选中 t=0.5 且 canary 与基线相同）、docs/classifier-v5-plan.md（NLI 模型 MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli、三原子假设与 v 公式、非退化护栏三条件、CFDA 定义）、docs/classifier-v5-run.md（护栏数值 0.9026 < 0.9129、recall 0.6815 < 0.75、CFDA 633 组三元组与 λ=0.25 fallback、FP 25/60→12/60、TP 20/20、AUROC 0.9000、STOP 条款）、sop-v1-storyboard.md ①（harness 不变量数字与环境口径）。查不到或口径不一的，一律未写入。
