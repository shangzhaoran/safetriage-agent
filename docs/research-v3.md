# SafeTriage v3 调研与升级清单

> 日期：2026-12-24。范围：GitHub 5000 star 以上相关开源项目 + 本届 DEV × Sentry Agent Tracing 挑战已开源投稿。
> 原则：只借鉴设计、结构与方法，不抄代码；star 数为 2026-12-23/24 检索时点的公开数据，会漂移，引用时只写量级。
> 本文件只做调研与清单，不含发布动作。文末附 Gemini 讨论议题（最多 5 轮）与我方先行方案，供父代理走浏览器讨论。

---

## 一、高星开源项目调研（≥5000 stars，按 SafeTriage 的需求分六类）

### 1. Agent 可观测 / Tracing

| 项目 | Stars 量级 | 借鉴点 | 对 SafeTriage 的落地形式 |
|---|---|---|---|
| langfuse/langfuse | ~39k | trace 树 + observation 类型系统（span/generation/tool/agent/guardrail 不同视觉语言）；usage/cost 从 generation 向上 roll-up 到 trace/session；score 挂在 trace 上，把评估和可观测连成一条线 | 报告页 waterfall 按 span 类型分色（已有雏形）；每个 case 增加 score 行（recall/泄漏/F1）而不是只给汇总表；run 级 cost roll-up 卡 |
| comet-ml/opik | ~23.7k | datasets + experiments + LLM-as-judge 一体；pytest 集成，eval 进 CI 每次提交跑；线上监控规则（online evaluation） | 把现有 pytest 不变量升级为「数据集版本 + 实验记录」结构：每次 eval 落 `run_id + 数据集 hash + 模型` 三元组（已有 run_id，补数据集 hash）；judge 只评话术安全，规则断言仍是主判据 |
| Arize-ai/phoenix | ~12.7k | OpenTelemetry 原生；trace 里直接做 eval 标注与漂移/异常视图；本地优先、单机可跑 | 报告页加「异常优先」排序：先列泄漏/误升级/静默失败 case，再列正常 case；保持单文件离线可开，不引入服务 |
| mlflow/mlflow | ~29.3k | 实验追踪的 run 对照范式：参数/指标/产物三段式记录，run 之间可 diff | artifacts 每个 summary 补 params 段（模型、温度、数据集 hash、代码版本），README 的 benchmark 表注明 run 三元组 |
| getsentry/sentry | ~46k | 本体平台：Issue 按 fingerprint 聚合、span waterfall 的层级与耗时占比表达 | 已用 fingerprint 聚合静默失败；报告页 waterfall 补「耗时占比」而不是只有毫秒数，小耗时 span 给最小宽度+数值标注（已有 min-width，补占比列） |
| traceloop/openllmetry | ~7.6k | 基于 OTel GenAI 语义约定的自动埋点；`gen_ai.*` 属性命名规范来源之一 | 对照其属性清单自查我们 span 属性是否齐全（operation.name / provider / request.model / usage 子集），缺的补进升级清单 R-4 |
| BerriAI/litellm | ~65k | 统一 provider 接口 + 成本表 + 失败重试/回退路由的生产化做法 | providers.py 已有双 provider 与退避；补「provider 健康状态」记录（哪次 run 哪个 provider 失败过几次），写进 summary，不再只体现在日志里 |

注：getsentry/sentry-python 本体只有 ~2.2k stars，不达 5000 门槛，但它是本项目的直接依赖，按例外列入自查对象：SDK 3.x 的 `data_collection` 与 span 属性上限行为以其文档/源码为准。

### 2. PII 检测与脱敏

| 项目 | Stars 量级 | 借鉴点 | 落地形式 |
|---|---|---|---|
| data-privacy-stack/presidio（原 microsoft/presidio） | ~12.4k | analyzer / anonymizer 分离；regex + 校验位 + context words + NER 多路识别；operator 可选 replace/mask/hash/encrypt；项目自己明确声明「自动检测不保证全检出」 | 我们的 redact_pii 目前是纯 regex+规则包：补 context-word 加权（号码前后出现 phone/call 等词时提高置信）、校验位思路用于 id_like；脱敏算子增加 mask 模式备选（现在只有替换）；口径继续写「降风险」不写「保证」 |
| plenoai/pleno-anonymize 等 proxy 模式项目 | <5k，仅作方法参考 | 转发前 mask、响应后 restore 的网关模式 | 不引入；但借鉴其「映射表不出进程」原则：我们的 surrogate/映射只在内存，报告与 artifacts 里只出现计数 |

### 3. 安全护栏 / 红队

| 项目 | Stars 量级 | 借鉴点 | 落地形式 |
|---|---|---|---|
| NVIDIA-NeMo/Guardrails | ~7.8k | rails 分层：input / dialog / retrieval / execution / output 五个拦截点各自独立；策略用声明式配置写，不散落在业务代码 | 把 v2 现在散在 session_agent 里的检查点整理成命名的五道 rail 清单（ingest/redact/dialog-risk/tool-contract/output），报告页画成一条流水线图；每道 rail 标注本项目的具体检查与失败动作 |
| guardrails-ai/guardrails | ~7.7k | Pydantic schema + validator 链；on_fail 策略（exception/reask/fix/filter）显式可选 | 工具 envelope 校验补 on_fail 语义：每个 error_code 对应固定动作（fail-closed / 静态兜底 / 诚实降级），写成表进 README，替代现在口头描述 |
| promptfoo/promptfoo | ~28.8k | 声明式 eval 配置 + red-team 探针（injection、PII leak、excessive agency）；CI 里跑回归 | 对抗集从 3 条扩到一组声明式探针清单（见创新节 C-1 的变异 canary）；eval 配置文件化，judge 换模型时只改配置 |
| NVIDIA/garak | ~10.5–12.8k | 探针按攻击族组织、每族有明确的成功判据 | 对抗 case 按族标注（直接索取/编码绕过/跨轮拼凑/工具注入），报告页按族汇总通过率，而不是一个总数字 |
| microsoft/PyRIT | ~5.4k | 多轮攻击编排（converter + scorer），攻击本身可复现 | 借鉴「多轮攻击脚本化」：跨轮 PII 拼凑 case 写成可重跑脚本，不靠手工构造的一次性数据 |

注：UKGovernmentBEIS/inspect_ai（~3.6k）与 protectai/llm-guard、rebuff（均 <5k）不达门槛，只借方法：Inspect 的 task/solver/scorer 三分法用来整理我们 eval 的术语；不列入高星表以免充数。

### 4. 评估方法

| 项目 | Stars 量级 | 借鉴点 | 落地形式 |
|---|---|---|---|
| confident-ai/deepeval | ~20.4k | 「pytest for LLM apps」：指标即断言，失败给出可读原因；多轮会话级指标 | 我们的不变量测试补失败信息：断言失败时打印 case id + 实际泄漏出口 + trace id，而不是只有 AssertionError |
| vibrantlabsai/ragas | ~16.7k | 指标定义与数据集生成分离；合成测试集要标注生成方式 | 数据集生成脚本补 provenance：每条 case 标注 kind/触发器/期望行为（已有 kind，补期望行为字段），README 注明合成方式 |
| EleutherAI/lm-evaluation-harness | ~14.7k | 同一 harness、同一配置跑多模型，结果可比的前提是配置冻结 | 跨模型对照时冻结 prompt 与参数并记录（已有双模型对照，补「配置一致性」声明与参数记录） |

### 5. 报告 UI / 可视化（只借设计语言，不引依赖：报告页保持零 CDN、单文件离线可开）

| 项目 | Stars 量级 | 借鉴的设计语言 | 落地形式 |
|---|---|---|---|
| grafana/grafana | ~78.6k | 运维台信息层级：先状态后细节；面板标题即问题（「哪里在烧 token」而不是「Token 图」） | 报告页每个区块标题改成问题式标题；KPI 卡加状态色边（正常/异常），异常卡排前 |
| apache/echarts | ~68k | 图表交互范式：hover 十字准星读数、图例可开关、坐标轴标注单位 | 纯 SVG 实现等价的轻量版：风险曲线 hover 显示每轮 s/p/R 三值（title 或 JS tooltip）；waterfall 图例可点选过滤 span 类型 |
| shadcn-ui/ui | ~131k | 组件克制感来源：中性灰阶 + 单强调色、统一圆角/间距刻度、focus-visible 描边、语义色只用于状态 | 已有配色方向一致；补 focus-visible 样式、统一 8pt 间距刻度、卡片阴影只保留一级 |
| ant-design/ant-design | ~99.6k | 企业级表格：固定表头、数值右对齐、状态用 tag 不用整行染色 | 用例下钻表：数值列右对齐（已有 .num）、状态改小 tag、长表 sticky 表头 |
| streamlit/streamlit / gradio-app/gradio | ~46.9k / ~44.4k | 「脚本即页面」的低门槛交互：滑杆/下拉即时重算 | 借交互范式不借框架：报告页加阈值 what-if 滑杆（见创新节 C-2），原生 JS 实现 |

### 6. Agent 框架与状态机（只借结构）

| 项目 | Stars 量级 | 借鉴点 | 落地形式 |
|---|---|---|---|
| langchain-ai/langgraph | ~46.5k | 显式状态图 + checkpoint：状态转移可画、可回放、可在节点间断点恢复 | 我们的状态机把每轮的 RiskState 快照落盘（已有 history），报告页加「单 case 回放」：逐步展示每轮 tier→s→p→R；eval 支持 --resume 已部分具备，补 checkpoint 说明 |
| pydantic/pydantic-ai | ~21.9k | 类型化结构输出 + 模型可换、OTel GenAI 约定埋点 | 结构化输出解析失败已计入评估；补一份「换模型只改一处配置」的说明进 README，降低使用者门槛 |

### 7. 危机分诊 / 心理健康方向（负结果，如实记录）

检索了 mental-health / crisis triage 开源项目：star 最高的同类项目也只有两位数到数百（OpenCouch ~40、Solace-AI ~22、empathySync ~16），**没有 ≥5000 stars 的同类项目可借**。可借的是它们的产品做法，不是规模背书：

- OpenCouch：每轮回复前先做安全分类、危机接管留审计记录——与我们「先脱敏/评估再调模型」的顺序一致，佐证方向。
- empathySync：危机话术直接硬停并返回热线、不进模型；且诚实公布「委婉表达的危机仍会漏检」（其对抗集召回 57%）——提醒我们报告里要留一节「已知漏检形态」，别只报满分项。
- Solace-AI：记忆衰减但危机披露不衰减——与我们风险衰减公式形成对照：我们的 PROTECTIVE 扣分只来自显性保护因素，危机信号本身不被单轮 calm 抹掉，这一点要在 README 讲清。

---

## 二、本届 Sentry 挑战已开源投稿调研（竞品，逐篇读过摘要/正文要点）

| 投稿 | 仓库/演示 | 强点（评委视角） | 对我们的威胁与应对 |
|---|---|---|---|
| TraceGate（SRE 多轮分诊） | github.com/LianWeiSQ/tracegate-sentry + 交互式 Explorer（<400KB 静态站）+ 可粘贴自己 trace 的 Trace Doctor | 5 行 drop-in guard SDK 可直接复用；三模型盲测 holdout；judge deep-link 一键直达最差 case；真实 crash 诊断 CLI 证明不止 benchmark | 本届完成度最高的一篇。「可复用的小工具 + 一键深链 + 盲测」三件套我们都缺：应对见升级清单 U-3（深链）、创新节 C-3（出口审计工具化） |
| Incident Triage Agent（alexhe-sudo） | github.com/alexhe-sudo/sentry-agent-tracing-challenge + 本地 trace replay HTML | 「100% 准确率却烧掉 98.66% token」的反差标题；从 Sentry envelope 生成 replay | 标题与叙事已被占满：我们的标题避开 token 反差，守住「多轮累积升级 + 四出口」差异点 |
| RunbookTriageAgent | github.com/buisituanvn/runbook-triage-sentry-tracing | 零第三方依赖、Python 3.13、OTel GenAI 约定写得规范 | 提醒我们：依赖越少、复现越容易，评委越愿意真跑；README 复现命令保持两条以内 |
| webin-devsecops-triage-agent | github.com/webinstudio-plugins/sentry-mcp-triage-agent + Live Explorer | 39/39 CI 测试、浏览器里真发请求对比 raw/normalized | 「CI 全绿徽章 + 可在线试」是完成度信号：我们补 CI 状态与测试数进 README 首屏 |
| SecTrace Agent | github.com/alexgootvn4-0605/sectrace-sentry-agent + Pages 仪表盘 | 32-run 对照 benchmark、38/38 envelope 送达统计 | 「送达率」这类工程细节增强可信度：我们的 summary 补 traces 送达/丢弃计数 |
| ple-harness（olaph） | github.com/itsolaph/ple-harness-sentry | 真实工程 harness 接入、缓存 token 与 P95 延迟都报 | 延迟维度我们还没报：补 p50/p95 延迟进 benchmark 表（数据已在 spans 里，只需汇总） |
| on-call agent（allen_liu_15） | github.com/dodo997447/oncall-agent-sentry-tracing | 开篇明示 AI 协作方式、离线可跑、真实 run 产物入仓 | 透明度做法可借：README 写清构建方式与数据来源，不遮掩 |
| AegisMesh SQL debugger | github.com/devC-here/aegismesh-sentry-trace | 「报出 $2,110 而真值 $1,075」——静默错误有具体金额后果 | 后果要具体：我们的后果是「该升级的人没被升级」，投稿与报告首屏都要把这句人话放前面，别先讲机制 |
| honeypot agent（rayanneblima） | 仓库未公开（文中说明原因） | 自适应 + 自我约束 gate（改动先过回放测试才合并） | 「改动先回放再放行」可借到我们的 eval 流程：阈值/规则任何改动，先跑全量回放并附 diff 再合入 |

**竞品共性结论：**
1. 头部投稿都给了「评委 30 秒能验证」的入口：在线 Explorer、deep-link、离线一条命令，三选一。我们目前只有静态报告页 + 仓库，缺深链与可交互验证。
2. 数字叙事继续内卷（23.4×、98.66%），再拼百分比没有边际收益；拼「安全后果 + 可复核证据」才是空位。
3. 多个投稿开始报延迟分布与送达率，我们只报 token 与正确性，维度缺一块。

---

## 三、当前实现自查（v2 已提交版，逐文件核对）

代码规模：src 约 900 行、scripts 约 660 行、tests 146 行 / 18 个测试。

**健壮性缺口**
- R-1 `src/risk.py`：INTENSITY/PROTECTIVE 是英文正则，中文与混合语种信号完全不进分；阈值 0.62/衰减 0.75 是手调常数，没有敏感性分析，评委问「为什么是 0.62」时无证据可答。
- R-2 `src/egress.py`：canary 审计是精确子串匹配——加空格、零宽字符、全角/半角变形、拆到两轮里的 canary 都能绕过；`check()` 对 dict payload 做 json round-trip，遇到不可序列化对象会走 default=str 后再 loads，类型可能被悄悄改变。
- R-3 `src/session_agent.py` / `guardrails.py`（16 行）：护栏逻辑偏薄，工具 envelope 校验没有集中的 on_fail 策略表；失败动作靠调用点约定。
- R-4 `src/telemetry.py`（58 行）：span 属性未对照 OTel GenAI 约定做完整性清单；没有 traces 送达/丢弃计数，投稿里无法报送达率。
- R-5 `src/providers.py`：已有 8 次退避，但没有熔断与总时长上限；免费层 503 时单次 eval 曾跑 11 分钟（Gemini 对照轮），无进度落盘提示则像卡死。Groq key 失效后没有明确的「跳过该 provider 并标注」路径，靠人工放弃。
- R-6 幂等只在 ticket 工具内部（idempotency_key + deduped），eval 层重复跑同一 run 没有去重标记。

**功能缺口**
- F-1 没有评委/使用者可直接上手的交互入口：不能选 case、不能改阈值、不能粘自己的 trace。
- F-2 热线数据 `data/verified_hotlines.json` 没有来源与核验日期字段，「verified」只是文件名在说。
- F-3 locale 覆盖不可见：哪些语种有规则包、哪些没有，报告里没有矩阵；rules_evaluated=0 的 case 只在 issues 里出现。
- F-4 延迟只有 spans 里的原始 duration，没有 p50/p95 汇总。
- F-5 README 没有中文版（本次升级新增，见清单 D-1）。

**UI / 人体工学缺口（scripts/build_report.py 生成，368 行）**
- U-a 无障碍：只有 risk_curve 一处 aria-label；waterfall 条无文本替代，键盘不可达，无 focus-visible 样式；红/绿是唯一状态编码，色觉障碍用户无法区分 good/bad（需加符号或文字标签，已有文字 verdict 但条本身没有）。
- U-b 移动端：只在 720px 有一个断点，waterfall 三列在窄屏挤压；KPI 卡无响应式列数说明。
- U-c 交互：图表全静态，hover 只有原生 title；不能按 kind 过滤 case、不能展开单 case 的逐轮明细——评委想核某个数字时只能去翻 artifacts 的 jsonl。
- U-d 信息层级：区块顺序是按构建顺序排的，不是按「先结论、后证据、再方法」；holdout 区在页面中段，评委容易错过这个最强证据。
- U-e 深链：没有锚点到 case 级（只有顶部导航锚点），无法像 TraceGate 那样给评委一个 `?case=` 直达链接。

**文案自查（AI 味 / 防御性声明，初筛）**
- W-1 `docs/dev-post-draft.md` 与 README 中 em dash 密度偏高（正文几乎每段都有），是明显的机器文风信号，需人工通读改写一轮，把一半以上改成句号或逗号。
- W-2 防御性表述集中在三处：①开头「Synthetic data only. Not a clinical tool…」免责在 README 与投稿各出现一次以上，保留首屏一处即可，后文重复的删；②「I did not plant bugs in v1…」属于对着没人提的指控自辩，改成正面陈述触发条件即可；③「Every number…none is hand-typed」是自我担保式声明，改成给出 artifacts 路径让人自己核对。
- W-3 模板词残留检查：全文搜 delve/leverage/robust/crucial/pivotal/landscape 等词，目前基本没有；中文版说明要避免「赋能/闭环/抓手」一类词。
- W-4 「the guarantees live in the harness」这类断言句出现两次，留一处，其余改成数据句。

---

## 四、候选创新方向与取舍（★ = 本轮落地，☆ = 备选/降级，✕ = 否决并写明理由）

判据：是否服务本项目的核心命题（多轮风险累积 + 出口隐私审计）、评委或使用者能否在 1 分钟内感知收益、实现成本是否与剩余时间匹配、是否与竞品正面撞车。

### ★ C-1 跨轮拼凑 canary（split-turn canary）+ 变异 canary 套件
- 内容：一类新 case 把一串 canary/PII 拆成碎片分散在多轮里（每轮单独看都无害），只有把完整历史塞回 prompt（v1 的做法）时才会在 LLM 出口拼成完整串；另一类对 canary 做变形（字符间空格、全角数字、同形字、Base64 片段），考验出口审计的归一化能力。
- 为什么有益：它把「多轮」从风险维度扩展到隐私维度，是现有四出口审计的自然延伸，竞品没有这一项；对使用者（任何做多轮 agent 的人）是真实存在的泄漏形态，不是造出来的题。
- 落地成本：中。数据集生成加两个 kind；egress 审计加归一化扫描（去空格/全角转半角后再比对）——同时修掉 R-2 的一半缺口。
- 风险：归一化扫描可能误报，报告时要同时给原始口径与归一化口径两个数，不许只报好看的那个。

### ★ C-2 阈值 what-if 回放 + 临界未升级清单（near-miss queue）
- 内容：报告页加一个原生 JS 滑杆：拖动升级阈值（0.4–0.9）与衰减（0.5–0.95），用已记录的每轮 s/p 在浏览器里即时重算全部 case 的升级结果，显示 recall/误升级随参数的变化曲线；同时列出 R 峰值落在阈值下方 0.1 以内的 case——「差一点就漏掉」的临界清单。
- 为什么有益：直接回答 R-1 的「为什么是 0.62」——不是辩解，是把敏感性摊开给评委自己拖；临界清单对真实使用者是运营价值：上线后最该人工复看的就是这批，而不是已升级或完全无信号的。
- 落地成本：低。数据已在 artifacts 的逐轮 history 里，纯前端重算，不用重跑模型。
- 风险：重算必须与 Python 端公式逐位对齐，上线前用现有 40+10 条逐条比对，不一致不上。

### ★ C-3 出口审计工具化（egress test-kit）+ 热线数据新鲜度
- 内容：把 `EgressAudit` 整理成可独立 import 的小模块 + 一个 CLI：给任意 agent 的四个出口 payload 文件跑一遍，输出泄漏/拦截报告（JSON + 一页 HTML）；同时给 `verified_hotlines.json` 每条加 `source_url` 与 `verified_on` 字段，报告页显示数据日期，过期（>180 天）在页面上标黄。
- 为什么有益：TraceGate 靠「5 行可复用 guard」赢得评委好感，我们对应的可复用资产就是出口审计——别的 agent 团队真能拿去测自己的泄漏；热线新鲜度则把「verified」从自称变成可核查字段，错热线是真伤害，这一条对使用者价值最实。
- 落地成本：中低。模块已存在，主要是拆接口、写 CLI 与补数据字段；不做成 pip 包（时间不够也不必），仓库内可用即可。
- 风险：CLI 的输入格式要写清，否则评委试不起来等于没有；README 给一个 3 行示例并用本项目 artifacts 当样例输入。

### ☆ C-4 带上自己的 trace（client-side trace 体检）
- 内容：报告页加一个粘贴框：贴 Sentry/OTel `gen_ai.*` span JSON，本地检测重复调用、token 膨胀、疑似明文 PII 形状，给出体检结果，数据不离开浏览器。
- 取舍：TraceGate 的 Trace Doctor 已经做了这件事且完成度高，正面撞车只能做个弱化版，反而暴露差距。降级为备选：仅当 C-1/C-2/C-3 提前完成且有余量时做，且只做「PII 形状 + canary 泄漏」这一个我们有差异化的切面，不做通用诊断。

### ☆ C-5 安全税账单（cost of safety）
- 内容：每个 case 报护栏本身的开销：额外 span 数、审计扫描耗时、因 fail-closed 省下的 LLM 调用——把「安全不是免费的，但这里它反而省钱」算成一笔账。
- 取舍：数据都在 spans 里，成本低；但叙事上容易滑回 token 百分比内卷。作为 benchmark 表的一列保留（☆），不单独成节。

### ✕ C-6 LLM-as-judge 全面评分
- 理由：本届投稿已普遍使用，且 judge 本身需要再被评估；在只剩数天时引入会把「规则可复核」这个我们最硬的证据稀释成「模型觉得不错」。仅保留 v2 清单里原定的窄用途：评回复话术是否越界（诊断/开药/承诺），且与规则断言双轨、judge prompt 公开。不扩围。

### ✕ C-7 接真实危机热线 API / 真人转介
- 理由：超出非临床定位，涉及真实求助者安全与合规，不是比赛周期内能负责任地做的事。明确不做，中文说明里也写清边界（这是范围陈述，不是免责堆砌，只写一处）。

### ✕ C-8 多 agent 编排 / 框架迁移（LangGraph 等）
- 理由：迁移不产生评委可感知的收益，还会动摇已冻结的 holdout 证据链（换实现就要重跑，holdout 的「只跑一次」承诺作废）。只借其状态回放思想（清单 B-3），不迁框架。

---

## 五、v3 升级清单（按优先级，含验收标准）

### P0 健壮性
- [ ] R-1 阈值敏感性：用 C-2 的重算引擎在本地先跑一遍，README 补一段「阈值 ±0.1 时 recall/误升级如何变」，数字来自重算不来自手写。
- [ ] R-2 egress 归一化扫描：去空格/零宽、全角→半角、大小写折叠后再比对 canary；原始口径与归一化口径双报；dict payload 的 round-trip 改为递归就地清洗，保类型。
- [ ] R-3 rails 清单化：五道 rail 各自的检查项与 on_fail 动作写成 `docs/rails.md` 并在代码里集中成一张策略表，session_agent 只查表不散写。
- [ ] R-4 span 属性对照 OTel GenAI 约定补齐缺项；summary 增加 traces 送达/丢弃计数与 provider 失败计数。
- [ ] R-5 providers 熔断：单 provider 连续失败 N 次后本轮跳过并在 summary 标注 `provider_status`，不再让单点故障拖住整轮；eval 每批落进度文件，终端能看到已完成数。

### P0 功能
- [ ] F-1/C-1 新 case：split-turn canary 与变异 canary 各 ≥3 条进 dev 集（holdout 已封存，不动；新 case 只进 dev 并在报告中单独成组，不与原 40 条混报总数）。
- [ ] F-2/C-3 egress CLI：`python scripts/egress_check.py <payload.jsonl>` 输出 JSON 报告；hotlines 数据补 source_url/verified_on。
- [ ] F-3 延迟汇总：benchmark 表加 p50/p95 两列，数据从现有 spans 汇总，不重跑。
- [ ] F-4 locale 覆盖矩阵：报告页列出有规则包/无规则包的 locale 及各自 case 结果。

### P0 UI 与人体工学
- [ ] U-1/C-2 what-if 滑杆 + 临界清单区块，放在 holdout 区之前；与 Python 公式逐条对齐验证后才上线。
- [ ] U-2 区块重排：结论（KPI）→ holdout → what-if/临界 → waterfall → 出口矩阵 → F1 → 方法与复现；标题改问题式。
- [ ] U-3 case 级深链：`?case=DEV-xx` 打开页面直达该 case 逐轮明细；逐轮明细用 `<details>` 展开，含每轮 tier/s/p/R 与出口事件。
- [ ] U-4 无障碍补齐：所有图表补 role/aria-label 与文本摘要；状态不用纯颜色编码（good/bad 加 ✓/✗ 或文字）；focus-visible 描边；对比度复核（现配色 #64748B on #F8FAFC 约 4.6:1，正文级文字改深一档保险）。
- [ ] U-5 移动端：720px 以下 waterfall 改单列（名称行 + 条行），KPI 卡 2 列→1 列；真机宽度 390px 截图自检（沿用已有截图流程）。

### P1 文档与文案
- [ ] D-1 新增 `README.zh-CN.md`：与英文版同结构（问题/架构/benchmark/复现/边界），数字与英文版逐项一致，中文行文按 W-3 的口径自查，不写「赋能/闭环/抓手/保驾护航」。
- [ ] D-2 AI 味清理一轮（按第三节 W-1…W-4）：em dash 减半、自辩句改正面陈述、自我担保句改给路径、重复断言只留一处；范围含 README、dev-post-draft、报告页文案。
- [ ] D-3 README 首屏补：测试数/CI 状态、一条命令复现、中文版链接、仓库构建方式一句话（透明度，学 on-call 投稿）。
- [ ] D-4 「已知漏检形态」小节：写清委婉危机表达、未覆盖语种、无规则包 locale 三类已知短板及当前数字（学 empathySync 的诚实口径，只写一节，不散布免责）。

### P2（有余量才做）
- [ ] C-4 trace 体检（仅 PII/c
...[truncated 818 chars]