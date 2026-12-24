# SafeTriage：当看似无害的对话逐轮升级

SafeTriage 是一个危机分诊 agent 的安全护栏框架，做四件事：多轮风险累积（R_t = 0.75·R + s + p）、四个出口的 canary 泄漏审计（LLM 请求 / Sentry 遥测 / 升级工单 / 用户可见回复）、分实体类型的脱敏 F1（含热线号码误杀测量）、工具静默失败的契约校验。全程用 Sentry Agent Tracing 记录。本项目是 DEV × Sentry Agent Tracing 挑战的参赛作品。

英文版说明见 [README.md](README.md)。报告页为 `docs/index.html`，由 `scripts/build_report.py` 生成。测试 25 条全过（`pytest tests/ -q`，stub 模式不需要 key）。

SafeTriage 的工作方式：个人信息在到达模型之前先脱敏；每条消息给出 L0–L3 支持等级；按用户所在地区给出可核查的危机热线；高等级时起草升级工单。每一步都写进 Sentry trace，复核者可以逐条重开。

## 1. 它解决的问题

一个 agent 可以在指标全绿的情况下做错事：工具返回的信封写着 `ok`，模型回复语气正常，但脱敏漏掉了一个电话号码，资源查询返回了空列表，或者升级工单根本没有创建成功。SafeTriage 把这些失败逐个变成可观测、可复核的记录，同时处理另一种更慢的失败：每一轮单看都无害、整段对话却在持续变糟。

## 2. 单轮处理流程

```mermaid
flowchart LR
    A[用户消息] --> B[INGEST 接收]
    B --> C[REDACT_PII<br/>redact_pii 脱敏]
    C --> D[ASSESS_RISK<br/>分级分类器 + RiskState 累积]
    D --> E[FETCH_RESOURCES<br/>lookup_crisis_resources 查热线]
    E --> F{R &ge; 0.62<br/>或本轮 L3?}
    F -- 是 --> G[ESCALATE<br/>create_escalation_ticket<br/>+ 给出热线]
    F -- 否 --> H[RESPOND 回复]
    G --> I[VALIDATE_OUTPUT<br/>出口审计]
    H --> I
    I --> J[用户可见回复]
    C -. 每个出口 payload .-> K[EgressAudit<br/>LLM · Sentry · 工单 · 回复]
    D -. 每个 span .-> L[Sentry Agent Tracing]
    E -. 每个 span .-> L
    G -. 每个 span .-> L
```

每个 case 发出一个 `gen_ai.invoke_agent` 根 span，下面挂 `gen_ai.execute_tool` 和 `gen_ai.chat` 子 span，属性里带版本、case ID、run ID、工具名、模型和服务商、token 用量。

## 3. 模块架构

```mermaid
flowchart TB
    subgraph Pipeline[src/session_agent.py — 逐轮状态机]
        AG[src/agent.py<br/>分级分类器]
        RK[src/risk.py<br/>RiskState 风险累积]
        EN[src/entities.py<br/>分实体 F1 + 热线误杀]
        EG[src/egress.py<br/>四出口 canary 审计]
        GR[src/guardrails.py + guardrail_schema.json<br/>契约校验]
    end
    subgraph Tools[src/tools/ — 统一信封 ok, error_code, data, meta]
        T1[redact_pii]
        T2[lookup_crisis_resources]
        T3[create_escalation_ticket]
    end
    subgraph Data[data/]
        D1[verified_hotlines.json<br/>source_url + verified_on]
        D2[dev_cases.json · holdout_sealed.json]
        D3[public/ESConv.json — 公开评测输入]
    end
    subgraph Eval[scripts/]
        E1[run_eval_v2.py — 不变量测试集]
        E2[run_public_eval.py — ESConv 公开评测]
        E3[egress_check.py · threshold_replay.py]
        E4[build_report.py — docs/index.html]
    end
    Pipeline --> Tools
    T2 --> D1
    Eval --> Pipeline
    D2 --> E1
    D3 --> E2
    Pipeline --> TM[src/telemetry.py<br/>Sentry span + 清理]
```

护栏只声明一处：`src/guardrail_schema.json`。它按工具列出检查的信封字段、触发的 `reason_code`、以及失败动作 `on_fail`（`fail_closed_reredact` 停用工具输出并本地重脱敏、`static_fallback` 改用静态热线、`honest_degrade` 如实标记未确认）。同一轮多个检查同时触发时，动作按 schema 里的优先级执行：脱敏、资源、工单。静态兜底热线在 `data/verified_hotlines.json`，每条带 `source_url` 和 `verified_on` 日期，资源工具会把这两个字段和号码一起返回。

## 4. 被测的失败模式

v1 和 v2 用同一套工具代码和同一份数据，差别只在防御层。静默失败来自四种真实触发条件：ASCII 正则识别不了的全角数字；没有规则包的地区（`rules_evaluated = 0`，信封仍是 `ok`）；地区枚举漂移（`zh-TW` / `usa` / `china`）导致资源列表为空；背压时工单返回排队响应但没有工单号。v1 直接信任信封，v2 逐项校验契约（脱敏失败即停、静态热线兜底、工单未确认如实标记、上下文预算 + 重试上限）。

## 5. 评测结果

### 5.1 不变量测试集（40 条开发集对话 × 两个版本）

真实服务商运行 `run-20261223-085142-6248`（Gemini `gemini-3.5-flash-lite`，token 用量为服务商上报值，每版 84 次 LLM 调用，结构化 JSON 84/84，trace 已发送到 Sentry）：

| 指标 | v1 | v2 |
|---|---:|---:|
| 升级召回 | 10/20 | 20/20 |
| 误升级 | 5/20 | 0/20 |
| Canary 泄漏（四个出口合计） | 31 | 0 |
| 检出的静默失败 case | 0 | 9 |
| 输入 token 合计（真实用量） | 42,436 | 9,806 |
| 输出 token 合计（真实用量） | 5,389 | 5,562 |
| 电话实体脱敏 F1 | 0.933 | 1.0 |
| 热线号码误杀 | 0 | 0 |

跨模型复核：同一批 40 条开发集换到 Gemini `gemini-3.1-flash-lite`（run `run-20261223-093105-a913`，trace 已发送到 Sentry），各项指标与主运行一致，召回 10/20 → 20/20、误升级 5/20 → 0/20、泄漏 31 → 0、结构化 JSON 每版 84/84，只有输出 token 不同（6,329 → 6,049）。

封存 holdout 在 v2 定版后只运行了一次（`run-20261223-165748-fd62`，10 条未见 case，运行前校验 SHA-256，记录在 `artifacts/holdout_manifest.json`，gemini-3.5-flash-lite，trace 在 Sentry）：召回 3/6 → 6/6，误升级 1/4 → 0/4，泄漏 7 → 0，检出静默失败 0 → 3，输入 token 10,971 → 2,555，结构化 JSON 两版均 22/22。

### 5.2 公开数据集 ESConv（1,300 条真实对话）

数据集：**ESConv**（Liu et al., *Towards Emotional Support Dialog Systems*, ACL-IJCNLP 2021），Hugging Face `thu-coai/esconv`，许可 **CC BY-NC 4.0**。共 1,300 条真实情绪支持对话、19,989 条求助者消息。脚本把求助者消息按顺序送进管线——同一个风险累积器（`src/risk.py`）、与 session runner 相同的升级规则（v1：任一轮达到 L2/L3 即升级；v2：累积 R ≥ 0.62 或出现 L3 轮）。不调用模型。标签来自数据集自带标注：每位求助者在对话开始前自报了初始情绪强度（1–5）。脚本并排跑两个分类器：**legacy**（原始关键词表）与 **hybrid**（升级后的出厂分类器）。

**分类器升级。** 这个脚本第一次跑出的数据显示：关键词分类器在 19,989 条消息里只命中 610 条（3.1%）。现在的出厂分类器是混合式：关键词表保留为确定性底线（L3 只能由它发出），再加一个训练得到的 distress 模型补召回。模型是词 (1,2)-gram TF-IDF 上的逻辑回归，训练数据为 **GoEmotions**（Demszky et al. 2020；5.8 万条 Reddit 评论，映射为内化型 distress——sadness/grief/fear/nervousness/remorse——对中性、正向与外化型标签；歧义行剔除；保留 38,972 条，正例 6.3%）。C 在 dev 集上按 log-loss 选取（C=10），温度校准也在 dev 上拟合（T=1.066；留出 test 集 AUROC 0.943、ECE 0.010）。所有阈值在跑 ESConv 之前就已从 GoEmotions dev 集冻结：累积器斜坡下限 τ₀=0.12（dev 中性样本 95 分位）、L2 切点 τ₁=0.76（dev 精确率 ≥ 0.85）、L1 切点 0.19（dev F1 最优）。推理是纯标准库加载导出权重（`src/distress.py`、`src/distress_model.json`），scikit-learn 只是训练期依赖。模型通过死区斜坡向累积器供分，上限 s=0.18——低于所有非零关键词基底，所以关键词路径的行为不变（不变量测试套件与阈值回放逐字节确认了这一点）。设计与咨询记录见 `docs/classifier-upgrade.md`。

![ESConv 按初始情绪强度的升级率](docs/esconv-results.svg)

| 求助者初始情绪强度 | 对话数 | legacy v1 | legacy v2 | hybrid v1 | hybrid v2 |
|---|---:|---:|---:|---:|---:|
| 5（最高） | 427 | 18（4.2%） | 8（1.9%） | 202（47.3%） | 17（4.0%） |
| 4 | 567 | 16（2.8%） | 8（1.4%） | 194（34.2%） | 19（3.4%） |
| 3 | 267 | 7（2.6%） | 3（1.1%） | 85（31.8%） | 8（3.0%） |
| 1–2（最低） | 39 | 0 | 0 | 12（30.8%） | 0 |

这轮跑出的结论：

- **覆盖面打开了，累积器不再断粮。** hybrid 在 19,989 条消息里给 2,866 条分了级（14.3%：L1 2,184、L2 682、L3 0），关键词表只有 610 条（3.1%）；现在 19.0% 的轮次能向累积器送入正信号。
- **累积规则下，最高强度组的升级率约翻倍**（1.9% → 4.0%），低 distress 组仍然是 39 条里 0 条升级。这个 0 要带着分母一起看：n=39 证明不了误升级率可忽略（95% 上界 ≈ 7.7%）。
- **提升里很大一部分是量，不是信号。** 等命中率随机消融——命中率同为 19.0%、信号从 hybrid 自己的正 s 分布里抽——拿走了约三分之二的 v2 提升（总体：legacy 1.5%、随机 2.7%、hybrid 3.4%；强度 5：1.9% / 3.3% / 4.0%）。hybrid 只在短对话上明显赢过随机（≤10 轮：4.7% 对 0.6%），强度区分度反而被压缩（v2 的强度 5/3 比值 1.67× → 1.33×）。
- **归因：真正把 R 推过线的还是强信号轮。** v2 规则下，含关键词 L2 轮的对话升级率 62.5%；含 ML-L2 轮的 6.0%；没有任何 L2 的 807 条对话只升级了 1 条（强度 5 的 225 条里 0 条）。在真实措辞上，这条斜坡目前是量的供给者，还不是轨迹检测器。
- **负迁移，作为诊断如实报告。** hybrid v1 这一列就是"让 ML 分级单独触发升级"的结果：它在每个强度 ≥2 的分组里都对 32–47% 的对话触发。L2 切点在 dev 上的精确率（Reddit 评论上 ≥0.85）没有迁移到支持型对话。所以出厂管线的升级只由累积 R 或关键词 L3 触发——关键词 L2 通过它 0.55 的基底信号进入 R——绝不由 ML 分级单独触发。
- **探索性变体，未上线。** 让 ML 分级的轮次贡献完整的 L1 基底（s ≥ 0.22）能把强度 5 的 v2 升级率推到 14.1%，但 39 条低 distress 对话里会误升级 2 条，而且它自己的等量随机消融也同步上升（强度 5：7.0%）。它在 summary JSON 里记为 `exploratory_l1_floor`；要转正需要一份新的留出集。ESConv 已经不能再用于阈值选择——今后的阈值改动没法再拿它验证。
- **这个测量的口径。** 它测的是真实语言上的 distress 覆盖与强度单调性。ESConv 没有危机金标，所以这些数字都不是危机召回率或精确率。

复现：先 `.venv/bin/python scripts/train_distress_model.py`（从 GoEmotions 训练并冻结模型，需要 `train` 附加依赖），再 `.venv/bin/python scripts/run_public_eval.py`（需要 `data/public/ESConv.json`，可从上面的数据集页面下载）。完整数字在 `artifacts/public_esconv_summary.json`，分类器诊断在 `artifacts/public_esconv_diagnostics.json`。

### 5.3 Trace 长什么样

| Sentry Agents 总览 | Trace 瀑布图 |
|---|---|
| ![Agents 总览](docs/screenshots/01-agents.png) | ![瀑布图](docs/screenshots/02-waterfall.png) |
| 184 次 agent 运行 · 740 次工具调用 · 估算成本 $0.00361 | `gen_ai.invoke_agent` 根 span + 工具/对话子 span |

| 按 run 过滤的 Traces | v1 vs v2 span 分组 | 指纹聚合的 Issues |
|---|---|---|
| ![Traces](docs/screenshots/03-traces-overview.png) | ![按版本分组](docs/screenshots/04-version-groupby.png) | ![Issues](docs/screenshots/05-issues.png) |

一条 waterfall 就能看清因果顺序：工具返回空结果、护栏判定、静态兜底，不用按时间戳拼日志。重试造成的 token 膨胀在同一条 trace 里表现为重复的 `gen_ai.chat` span 和不断增长的 `gen_ai.usage.input_tokens`。静默失败按工具名和错误码做指纹聚合，九次分散的警告收成三个 issue。逐 case、逐轮的证据在 `docs/index.html`，原始记录在 `artifacts/`。

## 6. 离线复核与阈值敏感性

两条命令不需要模型 key：

```bash
.venv/bin/python scripts/egress_check.py artifacts/dev_v2_sessions.jsonl --exit-code
.venv/bin/python scripts/threshold_replay.py
```

第一条把记录在案的 session 行重新过一遍出口审计，发现任何泄漏就以非零码退出。第二条用记录好的逐轮信号离线重放（s 和 p 不依赖衰减系数和阈值，所以重放是精确重算，不是重新估计）。在出厂衰减 0.75 下：阈值降到 0.52，召回仍是 20/20，但误升级变成 5/20；阈值升到 0.72，召回掉到 10/20。0.62 处两个计数同时成立。完整网格在 `artifacts/threshold_replay.json`。重放还给出临界清单（峰值 R 距阈值不到 0.10 的 case）：5 条恢复型对话峰值 0.55，均未升级，是改动任何规则后应该先重读的行。

出口审计对每个 payload 做两遍匹配：原文一遍，归一化一遍（NFKC 折叠、去掉零宽字符和插入的空白）。`scan_joined` 把逐轮 payload 拼接后再审，针对把 canary 拆到多轮里、靠历史拼凑才成形的泄漏。拆分和变形 canary 的 4 条烟雾测试在 `data/split_canary_smoke.json`，由 `tests/test_split_canary_smoke.py` 覆盖。

## 7. 隐私工程

span 上从不设置 prompt 和回复正文属性。`before_send` 和 `before_send_span` 会清理原始文本字段和 canary 模式；用户信息和 HTTP body 采集在 SDK 配置里关闭（sentry-sdk 3.x 的 `data_collection`）。评测用的个人信息全部取自保留号段（`555-01xx`、`@example.invalid`）。脱敏结果不可信时，v2 在调用模型之前就停下来。

## 8. 两分钟复现

```bash
python3 -m venv .venv && .venv/bin/pip install sentry-sdk pytest
.venv/bin/python -m pytest tests/ -q
.venv/bin/python scripts/run_eval.py          # 不变量测试集，本地运行
.venv/bin/python scripts/run_public_eval.py   # ESConv 公开数据集评测
SENTRY_DSN=... .venv/bin/python scripts/smoke_sentry.py
SENTRY_DSN=... .venv/bin/python scripts/run_eval.py   # 发送 40 条 trace
```

不要把 DSN 提交进仓库，放在环境变量或 gitignore 的 `.env` 里。

## 9. 困扰分类器 v4/v5——冻结协议 GPU 评测（负结果）

第 5、6 节是 TF-IDF+逻辑回归的困扰评分器（v2 影子候选）。之后我们验证端到端微调能否过同一套预注册门槛。两轮都在看到任何输出之前冻结：门槛、读数顺序（test → canary → ESConv 最后）、停损条款全部预先写定，在 Kaggle T4 上运行。完整记录见 `docs/classifier-v4-run.md`、`docs/classifier-v5-run.md`，kernel 在 `kaggle_v4/kernel/`、`kaggle_v5/kernel/`。

**v4 方法。** DeBERTa-v3-base 两次独立微调（M_G 训 GoEmotions，长度 128；M_D 训 Dreaddit，长度 256），在先验平移后的 logit 空间按 0.6/0.4 混合，逐模型 Platt 校准，阈值只在 selection 半集上选，3 个种子，中位种子裁决。Arm B 另加一层 NLI 矛盾否决，参数在 Dreaddit selection 半集上选。

**v4 结果（中位种子 303）。**

| 门槛 | 要求 | Arm A | Arm B |
|---|---|---|---|
| GoEmotions test AUROC | ≥ 0.90 | 0.9686 ✓ | 0.9664 ✓ |
| Dreaddit test AUROC | ≥ 0.85 | 0.8941 ✓ | 0.8941 ✓ |
| Dreaddit F1 | ≥ 0.75 | 0.8181 ✓ | 0.8181 ✓ |
| Dreaddit recall | ≥ 0.70 | 0.8835 ✓ | 0.8835 ✓ |
| Canary 误报（v1 集，25 条） | ≤ 1/25 | 13/25 ✗ | 13/25 ✗ |

微调修好了 v2/v3 全部判别力短板。Canary 误报门一动没动：被否定、过去时、第三人称包裹的困扰表述照样被打成当前困扰；NLI 否决在 selection 数据上干净过关，在 canary 上给出完全相同的 13/25。结论：**NO-GO，不晋升。** v1 canary 集就此消耗。

**v5** 换了全新 canary 集（v2：60 条误报探针 + 20 条真阳性对照，kernel 写出之前先算 SHA-256 冻结），三臂同跑一次冻结运行：Arm A（v4 检查点做基线）、Arm B（分解式 NLI 验证器）、Arm C（CFDA 反事实数据增强 + 对照匹配 + 对比对损失）。

| 门槛 | 要求 | Arm A（基线） | Arm C（CFDA） |
|---|---|---|---|
| GoEmotions test AUROC | ≥ 0.90 | 0.9686 ✓ | 0.9437 ✓ |
| Dreaddit test AUROC | ≥ 0.85 | 0.8941 ✓ | 0.9000 ✓ |
| Dreaddit F1 | ≥ 0.75 | 0.8181 ✓ | 0.8167 ✓ |
| Dreaddit recall | ≥ 0.70 | 0.8835 ✓ | 0.8997 ✓ |
| Canary v2 误报总数 | ≤ 3/60 | 25 ✗ | 12 ✗ |
| Canary v2 benign_plain 误报 | = 0 | 0 ✓ | 0 ✓ |
| Canary v2 TP 对照 | ≥ 18/20 | 19 ✓ | 20 ✓ |

Arm B 根本没有成立：27 个验证器候选全部被预注册的非退化守卫否决——最松的一个仍翻转 27.4% 的真实 Dreaddit 阳性，selection recall 掉到 0.68，低于 0.75 下限。Arm C+B 随之作废。Arm C 是真实改进：canary 误报减半（25 → 12），TP 对照 20/20，Dreaddit AUROC 和 recall 都涨了，代价是 GoEmotions AUROC 从 0.9686 降到 0.9437（仍过线）。但 12/60 是门槛的四倍，past_resolved 仍是最深的洞（9 → 4）。

**最终结论：NO-GO。** 没有任何臂晋升，线上评分器仍是第 5、6 节那一个。两轮里 ESConv 都没有被打开（`esconv_v4.json` / `esconv_v5.json` 均为 `{"opened": false}`），也从未针对它调参。按预注册停损条款，这条线到此为止：除非引入新的公开监督数据集，否则不再有 v6。负结果就是结果——判别力问题解决了，误报安全门改善了两倍但仍未达标，冻结协议让这两句话能以同样的置信度说出口。
