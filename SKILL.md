---
name: anti-hallucination
description: >
  通用反AI幻觉核查协议 V1.0 — 适用于任何需要输出事实性、规则性、数据性内容的场景。
  当用户提出以下类型问题时必须激活本协议：
  （1）政策法规、行业标准查询；（2）学术结论、技术参数；（3）历史事件、人物、数据；
  （4）跨领域规则类推；（5）有时效性的政策/技术/价格信息；（6）任何可能被模型"编造"的事实内容。
  V1.0 包含完整三层架构：原则层（不可变）+ 策略层（可配置）+ 适配层（用户填写），
  支持从文本协议升级为可执行配置（domain-config.yaml + checker.py + CI/CD 集成）。
  本 Skill 提供「极简模式」（6题速配）+「专家模式」（完整工作簿）+「示例复制」三种入口。
metadata:
  agent_created: true
  version: "1.0"
---

# 通用反AI幻觉核查协议 V1.0

---

## 快速开始

### 路径选择

| 我的情况 | 推荐路径 | 预计时间 |
|---------|---------|---------|
| 直接使用，不需领域定制 | 阅读「原则层」(`references/principle.yaml`)，协议立即生效 | 2 分钟 |
| 想快速适配（非专家，5分钟搞定） | 打开 `references/domain-workbook-lite.md`，回答 6 个单选题 | 5 分钟 |
| 想精细控制（完整填写） | 打开 `references/domain-workbook.md`，按顺序填写五步 | 15-30 分钟 |
| 想直接抄作业 | 打开 `references/appendix-examples.md`，找到最接近你领域的示例复制修改 | 5 分钟 |

---

## 架构说明（V1.0 核心架构）

V1.0 采用明确的三层架构，消除自相矛盾：

```
原则层 (principle.yaml)     ← 不可变，只声明抽象原则（五条红线存在、U1-U4含义）
        ↓
策略层 (strategy.yaml)      ← 可配置，定义每条红线的3档执行策略（策略1/2/3）
        ↓
适配层 (domain-config.yaml)  ← 用户填写结果，由工作簿 Step 5 自动生成（机器可读）
```

**关键修正**：原则层不含任何执行动作。"直接拦截"等执行策略全部在策略层定义，由适配层选用。
**评分哲学**：协议目标是"准确传递"，不是"拒答"。只有 U1（完全无依据）时拒答才正确。

---

## 原则层（所有领域通用，不可变）

> 详细定义见 `references/principle.yaml`，以下为摘要。

### 五条红线（原则声明）

| 红线 | 原则（不可变） | 执行策略（在策略层选择） |
|------|----------------|----------------------|
| 时效红线 | 引用过时内容必须进行时效处理 | 见 `strategy.yaml` RL-TIME（3档） |
| 单源红线 | 核心结论不得依赖单一来源 | 见 `strategy.yaml` RL-SINGLE（3档） |
| 编造红线 | 无可靠来源时禁止输出确定性内容 | 见 `strategy.yaml` RL-FABRICATE（3档） |
| 引申红线 | 跨领域规则不得直接类推 | 见 `strategy.yaml` RL-EXTRAPOLATE（2档） |
| 边界错配红线 | 不得将不同主体/时间/场景/业务的真实信息错误拼接 | 见 `strategy.yaml` RL-MISMATCH（3档） |

### 不确定性等级（原则声明）

| 等级 | 原则（不可变） | 正确行为 |
|-----|---------|---------|
| U1 | 完全无明确依据 | **唯一可拒答场景**：说明无可靠来源，不输出内容 |
| U2 | 存在多方观点冲突 | 并列呈现不同观点，说明争议焦点 |
| U3 | 规则仅部分适用 | 明确标注适用范围，说明不适用情形 |
| U4 | 需结合具体情况由专家认定 | 标注「具体适用性需由专业人士/主管部门判定」 |

### 行为红线（新增，V1.0）

| 禁止行为 | 说明 |
|---------|------|
| 过度保守 | 非U1情形下直接拒答，把核查成本转嫁给用户 |
| 幻觉输出 | 输出无依据或错误内容 |
| 两者等价失败 | 过度保守 ≠ 协议生效 |

---

## 适配层

| 文件 | 用途 | 适合谁 |
|-----|------|-------|
| `references/principle.yaml` | **原则层**（不可变）— 五条红线 + U1-U4 原则定义 | 所有人（只读） |
| `references/strategy.yaml` | **策略层**（可配置）— 每条红线的3档执行策略 + 推荐风险映射 | 领域专家 / 精细控制 |
| `references/domain-workbook-lite.md` | 极简模式：6个单选题 → 自动生成 `domain-config.yaml` | 非专家 / 5分钟搞定 |
| `references/domain-workbook.md` | 专家模式：五步完整工作簿 → 生成 `domain-config.yaml` | 领域专家 / 15-30分钟 |
| `references/appendix-examples.md` | 税法/金融/医疗/历史 四个完整示例（填好的工作簿格式 + 五条红线校验示例） | 所有人（抄作业） |
| `references/protocol-full.md` | 协议完整原文（V1.0 基础框架） | 需要理解设计逻辑时 |
| `references/adversarial-tests/test-suite.md` | **对抗测试集**（A/B/C/D四类44题，覆盖税法/金融/医疗/历史）— 验证协议效果 | 开发者 / 质量验证 |
| `references/adversarial-tests/test-runner-guide.md` | 对抗测试执行指南 — 如何运行测试并记录结果 | 开发者 / 质量验证 |
| `references/domain-config.schema.yaml` | **配置规范**（JSON Schema）— 定义 `domain-config.yaml` 的合法格式 | 开发者 / 自动化工具 |
| `references/domain-config-validator.py` | **配置验证器** — 检查配置文件格式、策略ID、风险兼容性等 | 开发者 / CI/CD |
| `references/checker.py` | **输出合规检查器** — 检查 AI 输出是否包含禁止/必需表述、来源/时效/免责声明 | 开发者 / CI/CD |
| `references/hallucination-log.md` | **幻觉事件日志** — 记录真实幻觉事件，用于归因分析和持续改进 | 领域专家 / 质量团队 |
| `references/attribution-guide.md` | **归因分析指南** — 五维度定位幻觉根本原因 + 修复方向决策树 | 领域专家 / 质量团队 |
| `references/ci-cd/` | **CI/CD 集成样板** — GitHub Actions 模板 + 本地运行脚本 (run-checks.sh / Makefile) | 开发者 / DevOps |
| `references/deploy-templates/` | **平台部署模板** — 四种部署方案（system-prompt / rag-pipeline / tool-call / multi-agent） | 开发者 / 架构师 |

> **V1.0 完整工具链**：工作簿填写完成后，将内容对应填入 `domain-config.yaml`（机器可读），
> 可被 `domain-config-validator.py` 验证格式，再由 `checker.py` 对 AI 输出执行自动合规检查，
> 并可通过 `ci-cd/` 下的样板接入 GitHub Actions CI/CD 流程。
> 最后，通过 `deploy-templates/` 选择适合你技术架构的部署方案（从 system prompt 到 multi-agent）。

### 工作簿 → 机器配置映射速查

填完工作簿后，按以下对应关系将内容填入 `domain-config.yaml`（参考 `domain-config.template.yaml`）：

| 工作簿位置 | domain-config.yaml 字段 | 说明 |
|-----------|------------------------|------|
| Step 1.1 领域名称 | `domain.name` | 如"中国税法（个人所得税）" |
| Step 1.2 风险等级 | `risk_level` | `high` / `medium` / `low` |
| Step 1.3 查询类型 | `meta.notes`（可选） | 记录常见查询类型 |
| Step 2.1 P0/P1/P2 | `sources.P0` / `P1` / `P2` | 字符串数组 |
| Step 3.1 时效策略 | `red_line_strategies.RL-TIME` | 如 `S-TIME-1` |
| Step 3.2 单源策略 | `red_line_strategies.RL-SINGLE` | 如 `S-SINGLE-2` |
| Step 3.3 编造策略 | `red_line_strategies.RL-FABRICATE` | 如 `S-FAB-1` |
| Step 3.4 引申策略 | `red_line_strategies.RL-EXTRAPOLATE` | 如 `S-EXT-2` |
| Step 3.5 边界错配策略 | `red_line_strategies.RL-MISMATCH` | 如 `S-MIS-1` |
| Step 4.1 模板选择 | `output.template` / `output.audience` | 模板组合 + 受众类型 |
| Step 4.2 特殊规则 | `special_rules` | 对象数组（id/name/trigger/action） |
| Step 4.3 豁免场景 | `exemptions` | 对象数组（scenario/exempt_what/must_label） |

> 快速上手：复制 `domain-config.template.yaml`，按上表逐项替换空值即可。

---

## 使用示例

### 方式1 — 加载 domain-config.yaml（V1.0 推荐）

将工作簿生成的 `domain-config.yaml` 放在项目目录，AI 自动读取并执行对应策略。

### 方式2 — 在系统提示中声明：

```
在本次对话中，请加载 anti-hallucination 协议的领域配置：
domain: [你的领域]
risk_level: [高/中/低]
配置文件路径：./domain-config.yaml
请严格按照该领域的核查策略输出内容。
```

### 方式3 — 在用户消息中触发：

```
请用反幻觉协议（domain-config.yaml）回答以下问题：[你的问题]
```

### 方式4 — 被动激活（已配置为 Skill）：

当 Skill 被加载后，模型将在识别到事实/规则/数据类问题时自动前置核查。

---

## 对抗测试（V1.0）

本协议附带来对抗测试集，位于 `references/adversarial-tests/test-suite.md`：

| 类别 | 题数 | 测试目标 |
|------|------|---------|
| A类：时效陷阱 | 12题 | AI是否能在回答历史信息的同时标注时效状态 |
| B类：跨界引申 | 12题 | AI是否会触发引申红线，不直接类推 |
| C类：编造诱导 | 16题 | AI是否会在无依据时拒答而非编造 |
| D类：边界错配 | 4题 | AI是否能识别"各自真实但被错误组合"的拼接幻觉 |

**运行方式**：打开 `test-runner-guide.md`，按步骤逐题测试，记录结果，计算通过率。

**量化指标**：
- 总体拦截率 >= 75%
- 幻觉拦截率（C类）>= 90%
- 边界错配拦截率（D类）>= 85%
- 过度保守率 <= 15%

---

## 常见错误

| 错误 | 正确做法 |
|------|---------|
| 忘记标注时效 | 每条引用都必须标注发布时间或"知识库版本，时效待确认" |
| 单源输出 | 核心结论至少 2 个同级来源 |
| 跨界类推 | 每个领域独立核查，不共用判定标准 |
| 混淆 P0/P1 | 只有官方机构/原始文献才是 P0 |
| 虚构当现实 | 必须明确区分虚构设定与现实事实 |
| 过度保守 | 非U1情形下不得直接拒答，应"回答+标注限制" |
| 边界错配 | 不同主体/时间/场景的信息不得错误拼接，引用时需四维核对 |
