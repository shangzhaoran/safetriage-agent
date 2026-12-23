# SafeTriage 研究笔记：开源项目与 DEV 挑战投稿借鉴

> 日期：2026-12-23。目的：用户批评首版太浅、颜值不行，要求用足 5 天打磨。
> 原则：只借鉴设计/结构/叙事，不抄袭代码；所有链接为检索到的出处。

## 一、DEV Sentry Agent Tracing 挑战：赛道已经很挤

出处：DEV 趋势页汇总了本届大量投稿
- https://dev.to/trending/sentry-agent-tracing-ai-debugging
- https://dev.to/trending/sentry-ai-agent-tracing-in-python

从标题即可看出同质化严重，绝大多数是同一套叙事：
- "My agent made 26 model calls to do 3 things"
- "How Sentry Caught a 97.6% Token Waste Loop"
- "One broken tool call cost my research agent 11x the tokens"
- "Tracing an Incident Triage Agent: Catching a 93.6% Token-Bloat Loop, a Silent Tool Failure, and a Trace PII Leak"（与我们题材高度重叠！）
- "IncidentMedic: 85.1% Silent Tool Failure Storm on Live DeepSeek and Cut Input Tokens by 73.1%"
- "I traced 200 agent runs. The traces showed the agent lying 50 times."
- "TraceGate: 3.06x Token Bill, 5/8 Holdout Regression, 11.3x Closed-Loop Win"

**关键教训：**
1. "静默失败 + token 膨胀 + 百分比下降" 是本届的默认模板，我们首版正好撞模板，评委看第 50 篇时不会有记忆点。
2. 强投稿的共同点：**真实模型**（Live DeepSeek、3B 本地模型、Gemma-4-12B）、**具体数字叙事**（26 次调用做 3 件事、200 runs 说谎 50 次）、**holdout/对照实验**（TraceGate 的 5/8 holdout regression）、**失败先行**（先展示 agent 出丑，再展示 trace 如何定位）。
3. 差异化空间：危机分诊是安全关键场景，"HTTP 200 撒谎"的后果不是账单而是人命关天的转介失败——这是我们独有的叙事纵深，但必须用真实模型、多轮状态、评估严谨性把深度做出来，否则只是换皮。

## 二、开源可观测平台：UI 与数据模型借鉴

### Langfuse（MIT 核心，38k+ stars 量级）
- 借鉴点：trace 树 + observation 类型系统（span/generation/retriever/tool/agent/guardrail 用不同视觉语言）；generation 携带 model/usage/cost 并向上 roll-up 到 trace/session/day；score 挂在 trace 或 observation 上，把评估和可观测连起来。
- UI 模式：KPI 头（cost/tokens/latency/error）→ 时间序列 → 模型拆分表 → trace explorer（可搜索、点击展开父子树的 waterfall）。三层仪表盘：executive summary / model performance / session deep-dive。
- 出处：https://buildwithaitoday.com/track/ai-evals-llmops/learn/instrumenting-with-langfuse
- 出处：https://willboyden.github.io/portfolio/writing/langfuse-observability-pragmatic/
- 出处：https://nuniversity.pages.dev/en/courses/langfuse-observability/05-observability-dashboards-alerts-cost-monitoring/

### TraceMind / Traccia / PandaProbe（新兴开源）
- TraceMind：LLM-as-judge 自动评分、golden dataset eval suite、回归告警、prompt A/B 显著性、live trace streaming；README 用 "Without/With" 对照图开场，3 行接入。出处：https://github.com/Aayush-engineer/TraceMind
- Traccia：observe/evaluate/govern/prove 四象限；运行时治理（超支/循环/错工具在执行前拦截）；CI 中 eval 不过线就 fail PR。出处：https://github.com/traccia-ai/traccia-py
- PandaProbe：trace/evaluate/reflect 闭环，把失败证据写回 agent 的规则文件系统。出处：http://github.com:443/chirpz-ai/pandaprobe
- 全景对比（Langfuse/Opik/Phoenix/DeepEval/Promptfoo/Inspect 等）：https://incube.club/blog/top-github-repos-ai-agent-testing-observability

**对我们的启示：** 报告页不能只是一张对照表。要做成"运维台"：KPI 头 + waterfall 可视化（自绘 span 条）+ 用例下钻 + 评估分数层。评估维度借 DeepEval/Inspect 的"pytest for agents"思路：把断言写成可复现的 eval suite，而不是一次性脚本输出。

## 三、PII 脱敏：Presidio 生态

- Presidio（原 Microsoft，现 Data Privacy Stack，MIT）：analyzer（regex+校验位+context words+NER）/ anonymizer（replace/mask/hash/encrypt/custom）分离；官方警告"自动检测不保证全检出"，只能降风险不能证明合规——这个诚实口径要写进投稿。
- 出处：https://dev.to/m_t_ramkrushna/presidio-detect-and-redact-pii-before-your-prompts-reach-the-llm-1m3k
- 出处：https://www.sweat-digital.com/pii-redaction-tool-presidio/
- pleno-anonymize：LLM proxy 模式，转发前 mask、响应后 restore；结构化实体用 regex+checksum，自由文本用 NER。出处：https://@github.com/plenoai/pleno-anonymize
- SurrogateShield：一致性 surrogate 替换 + 对抗实验（拦截脱敏流量反推原文）+ per-entity F1/precision/recall + ablation。出处：http://github.com:443/sherwinvishesh/SurrogateShield
- Miraat（心理健康分诊）：PII redaction at ingress + 应用层加密 + crisis detection 三层；多轮对话先收窄问卷再评估。出处：https://@github.com/vikassahu1/Miraat

**对我们的启示：**
1. 脱敏评估要报 per-entity precision/recall/F1 和 leak rate，而不是只报"9/9 拦截"。
2. 加一个 canary/对抗实验：故意在合成文本里埋 canary token，验证它永不出现在 LLM 请求、Sentry span、日志、报告页四处——这是安全叙事的硬证据。
3. 多轮对话状态是心理分诊的真实形态：风险是跨轮累积的（连续 L2、情绪升级曲线），单轮用例显得假。

## 四、Sentry 官方规范要点

- Agent Tracing = 一次 run 的完整决策路径：invoke_agent 为容器，chat/execute_tool/handoff 为子 span；conversation 用 gen_ai.conversation.id 缝合多轮。
- AI Agents dashboard 需要至少一个定义良好的 AI span；属性用 gen_ai.operation.name/provider.name/request.model/response.model/agent.name/usage.input_tokens/output_tokens（cached/reasoning 是子集不是独立桶）。
- span 可携带 input/output（prompt、工具参数、响应），敏感数据必须在上报前清洗——我们的 before_send/before_send_span 双钩子方向正确，但要补 gen_ai.input.messages 的结构化清洗证明。
- 出处：https://docs.sentry.io/concepts/key-terms/agent-tracing/
- 出处：https://docs.sentry.io/platforms/ruby/tracing/instrumentation/custom-instrumentation/ai-agents-module/

## 五、真实 LLM 低成本接入（免费层，2026-12 核查）

- Groq Free：gpt-oss-120b/20b、qwen3.8-27b；OpenAI 兼容 API；限额有争议（不同来源 30RPM/1000RPD 与 12 月削减后 10RPM/100RPD 并存，8K TPM、200K TPD），以 console 实际为准。出处：https://humanrank.ai/best/free-llm-apis/ 、https://freevpslab.com/posts/free-ai-api-tiers-compared-2026/
- Gemini API Free：Flash/Flash-Lite 免费、无需绑卡；限额只在 AI Studio 显示；免费层数据可能用于改进产品——合成数据无碍，但投稿要声明。出处：https://aiforgeguide.com/free-llm-api-free-tier/
- 结论：真实 usage 完全可得，stub 估算 token 是本届强投稿面前最大的短板，必须换掉。双 provider adapter（Groq 主 + Gemini 备）还能顺带做跨模型对照，这本身就是加分实验。

## 六、叙事结构借鉴（强投稿共性）

1. 钩子标题 = 具体事故 + 具体数字，不用抽象词。
2. 开场先放失败现场（截图/trace），再解释系统。
3. 每个修复都有 before/after 同一用例的 trace 对照，而非只报汇总百分比。
4. 诚实 caveat 段：合成数据、非临床、检测不保证、免费层数据条款。
5. 可复现：一条命令跑 eval、judge 用自己 DSN 复现、artifacts 同源镜像。
6. 结尾升华到可迁移的工程原则（契约护栏、fail-closed、出口审计），而不是"感谢 Sentry"。

---

# v2 升级清单（5 天打磨版）

## A. 真实 LLM 接入
- [ ] Adapter 双 provider：Groq（gpt-oss-120b）主、Gemini Flash-Lite 备，OpenAI 兼容层统一；usage 取 provider 返回的真实 prompt/completion tokens，写入 gen_ai.usage.*。
- [ ] 结构化输出：JSON schema 约束分级结果（tier/confidence/rationale_code），解析失败本身计入评估（真实失败模式）。
- [ ] 限流韧性：429 指数退避 + --resume 断点续跑；eval 分批跑，避开 TPM 上限。
- [ ] 跨模型对照实验：同一 20+ 用例在两个模型上各跑一遍，报一致性/分歧案例——这是模板投稿没有的维度。

## B. Agent 深度
- [ ] 多轮对话状态机：session 级风险累积（连续 L2 升级、情绪轨迹、已提供资源去重），conversation.id 缝合 Sentry Conversations 视图。
- [ ] 工具重试策略分级：脱敏 fail-closed 不重试；资源查询 fail-safe 静态兜底；工单幂等键 + 有界重试 + 诚实降级话术；每种策略有对应 trace 证据。
- [ ] 用例扩容与分层：20 → 40（单轮 20 + 多轮 12 + 对抗/注入 8），holdout 集 10 条不参与调参，最后一次性报告（学 TraceGate）。
- [ ] 评估维度矩阵：静默失败检出、误报、per-entity 脱敏 P/R/F1、canary 泄漏率（四出口）、token/延迟/调用数、结构化输出合规率、跨模型一致性。
- [ ] LLM-as-judge 辅助评分（仅评话术安全性：是否诊断/开药/承诺），与规则断言双轨，judge prompt 公开。

## C. 报告页 UI 重设计（颜值）
- [ ] 现代运维台：深色侧栏 + 浅色内容区（或全深色高级感二选一，Gemini 评审定稿）；KPI 头卡片（检出率/token 降幅/误报/canary 泄漏）。
- [ ] 自绘 waterfall：v1/v2 同用例 span 条并排，红/绿状态色，hover 显示属性——这是截图和视频的主视觉。
- [ ] 用例下钻表：筛选（静默/膨胀/多轮/对抗）、逐条对照、trace_id 可复制。
- [ ] 图表：token 阶梯图、风险轨迹曲线（多轮）、per-entity F1 条形图；纯 SVG/CSS，无 CDN 依赖，离线可开。
- [ ] 排版：Inter/系统字体栈、8pt 间距、克制配色（中性灰 + 一个强调色 + 红绿语义色），杜绝默认表格感。

## D. Demo 视频升级（2.5–3 分钟）
- [ ] 脚本结构：0:00 事故钩子（真实失败 trace 特写）→ 0:20 系统一句话 → 0:40 v1 出丑（多轮升级被漏）→ 1:10 Sentry waterfall 定位 → 1:40 v2 同场景修复 + canary 零泄漏 → 2:10 评估矩阵 + holdout → 2:30 复现命令收尾。
- [ ] 画面：报告页 waterfall 与 Sentry 后台交叉剪辑，终端实跑 eval 一镜到底证明可复现。
- [ ] 英文旁白（TTS 或真人二选一），字幕烧录，无隐私露出，无痕窗口录制。

## E. 投稿打磨
- [ ] 标题去模板化：突出安全关键 + 多轮 + canary，如 "The Hotline That Wasn't There: Tracing Silent Failures in a Crisis-Triage Agent"（Gemini 三轮评审定稿）。
- [ ] 正文按强投稿结构重写，每节配图；caveat 段诚实完整。
- [ ] GitHub 仓库：README 首屏对照图 + 一条命令复现 + artifacts + 卫生脚本（0 密钥/0 真实号段）。
- [ ] 排期：12-24 真实 LLM+多轮；12-25 评估矩阵+holdout；12-26 UI 重设计；12-27 视频+投稿终稿；12-28 上午只读终检后提交（截止 15:59 台湾）。
