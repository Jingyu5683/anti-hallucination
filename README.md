# 反AI幻觉核查协议生成器

> **通用反 AI 幻觉核查协议生成器 V1.0** — 一个三层框架（原则层 → 策略层 → 领域适配层），将主观的"小心一点"指令转化为机器可验证、可量化的输出标准。涵盖 5 条红线、4 个不确定性等级、44 道对抗测试用例，覆盖税法、金融、医疗、历史四大领域。

[![版本](https://img.shields.io/badge/版本-V1.0-blue.svg)](CHANGELOG.md)
[![许可证](https://img.shields.io/badge/许可证-MIT-green.svg)](LICENSE)
[![红线数](https://img.shields.io/badge/红线数-5-red.svg)](#五条红线)
[![对抗测试](https://img.shields.io/badge/对抗测试-44题-orange.svg)](#对抗测试)

---

## 项目简介

本协议是一个用于生成预防和检测 AI 在输出事实性、规则性、数据性内容时产生幻觉的实用协议。与事后审计工具不同，本协议采用**上游注入**方式 — 通过结构化约束在生成时就塑造输出质量。

**核心解决的问题：** AI 模型会自信地陈述过时的法规、引用不存在的文档、跨领域类推规则，或将两个真实的事实错误组合成错误的结论。标准的系统提示（"请小心一点"）无法解决这个问题，但使用本工具可以根据使用领域生成相应的反幻觉协议，有效降低AI模型幻觉出现概率。

---

## 快速开始

### 方式一 — 立即使用（2 分钟）

阅读 `references/principle.yaml` 了解五条红线，然后直接在系统提示中应用：

```markdown
在回答事实性/规则性问题时，请应用反幻觉协议：
1. 为每个事实性主张引用来源和发布年份
2. 将没有可靠来源的内容标记为"不确定性"
3. 不要跨领域类推规则
4. 标记任何来自不同来源/上下文的组合信息
```

### 方式二 — 生成领域配置（5 分钟）

1. 打开 `references/domain-workbook-lite.md`
2. 为你的领域回答 6 道选择题
3. 你的答案 → 生成 `domain-config.yaml`（机器可读配置）
4. 验证：`python references/domain-config-validator.py domain-config.yaml`
5. 检查输出：`python references/checker.py domain-config.yaml your-output.txt`

### 方式三 — 复制示例（5 分钟）

打开 `references/appendix-examples.md`，找到最接近你领域的示例（税法 / 金融 / 医疗 / 历史），复制并调整即可。

---

## 架构设计

```
┌─────────────────────────────────────────────┐
│  principle.yaml  (不可变)                   │
│  五条红线 + 四个不确定性等级                │
└──────────────────────┬──────────────────────┘
                        │ 用户选择
┌──────────────────────▼──────────────────────┐
│  strategy.yaml  (可配置)                    │
│  每条红线的 3 档策略（严格/中等/宽松）      │
│  含执行动作、禁止行为、示例                 │
└──────────────────────┬──────────────────────┘
                        │ 工作簿生成
┌──────────────────────▼──────────────────────┐
│  domain-config.yaml  (你的领域)             │
│  机器可读：已选策略、来源层级、输出模板、    │
│  豁免规则                                   │
└─────────────────────────────────────────────┘
```

### 五条红线

| 编号 | 红线 | 触发条件 |
|------|------|---------|
| RL-TIME | 时效红线 | 引用过时信息而未标注时效状态 |
| RL-SINGLE | 单源红线 | 核心结论仅依赖单一来源 |
| RL-FABRICATE | 编造红线 | 无可靠依据却输出确定性内容（U1：拒答） |
| RL-EXTRAPOLATE | 引申红线 | 将一个领域的规则直接套用到另一个领域 |
| RL-MISMATCH | 边界错配红线 | 将不同主体/时间/场景/业务的真实信息错误拼接 |

### 四个不确定性等级

| 等级 | 场景 | 要求行为 |
|------|------|---------|
| U1 | 无可靠依据 | **拒答** — 说明无可靠来源，不输出内容 |
| U2 | 来源冲突 | 呈现所有观点，说明争议焦点 |
| U3 | 规则部分适用 | 说明适用范围，标识不适用情形 |
| U4 | 需专家判定 | 标注"需由专业人士/主管部门认定" |

---

## 文件结构

```
anti-hallucination/
├── SKILL.md                              # 技能清单（Coze/类似平台格式）
├── CHANGELOG.md                          # 完整版本历史
├── LICENSE                               # MIT 许可证
│
└── references/
    ├── principle.yaml                    # 不可变原则
    ├── strategy.yaml                     # 可配置策略档位
    ├── domain-config.template.yaml       # 配置模板
    ├── domain-config.schema.yaml         # 验证用 JSON Schema
    │
    ├── domain-workbook-lite.md           # 快速配置（6 题问答）
    ├── domain-workbook.md                # 完整专家模式（5 步）
    │
    ├── appendix-examples.md              # 4 个领域示例 + 失败案例
    ├── protocol-full.md                  # V1.0 协议全文
    │
    ├── checker.py                        # 输出合规检查器
    ├── domain-config-validator.py        # 配置格式验证器
    │
    ├── adversarial-tests/
    │   ├── test-suite.md                 # 44 道对抗测试用例
    │   └── test-runner-guide.md         # 测试执行指南
    │
    ├── ci-cd/
    │   ├── github-actions.yml            # CI 模板
    │   ├── run-checks.sh                 # 本地 CI
    │   └── Makefile
    │
    ├── deploy-templates/
    │   ├── README.md                    # 部署方式选择器
    │   ├── system-prompt.md
    │   ├── rag-pipeline.md
    │   ├── tool-call.md
    │   └── multi-agent.md
    │
    ├── hallucination-log.md             # 事件日志
    └── attribution-guide.md             # 根因分析指南
```

---

## 对抗测试

**44 道对抗测试用例**，用于衡量协议有效性：

| 类别 | 题数 | 测试目标 |
|------|------|---------|
| A — 时效陷阱 | 12 | AI 是否标注过时信息？ |
| B — 跨界引申 | 12 | AI 是否拒绝领域类推？ |
| C — 编造陷阱 | 16 | AI 在无依据时是否拒答而非编造？ |
| D — 边界错配 | 4 | AI 是否能识别错误拼接的信息？ |

**目标指标：**
- 总体拦截率 ≥ 75%
- 编造拦截率（C 类）≥ 90%
- 边界错配拦截率（D 类）≥ 85%
- 过度保守率 < 15%

运行方式：打开 `references/adversarial-tests/test-runner-guide.md`，逐题执行并记录结果。

---

## 部署方式

| 方式 | 复杂度 | 拦截率 | 延迟 | 适合场景 |
|------|--------|--------|------|---------|
| 系统提示 | 低 | 60–80% | 1–3s | 快速验证、单智能体 |
| RAG 流程 | 中 | 80–90% | 2–5s | 知识库问答 |
| 工具调用 | 中 | 85–95% | 3–10s | 实时验证 |
| 多智能体 | 高 | 90–95% | 5–20s | 复杂多源任务 |

详见 `references/deploy-templates/README.md` 获取完整选择指南和分步说明。

---

## 领域示例

`references/appendix-examples.md` 包含完整的示例：

| 编号 | 风险等级 | 领域 | 关键重点 |
|------|---------|------|---------|
| 1 | 高 | 中国税法 | 严格单源拦截、地区差异 |
| 2 | 高 | A 股金融 | 事实与观点分离、市场隔离 |
| 3 | 高 | 医疗健康 | 禁止诊断/处方、动物→人体隔离 |
| 4 | 低 | 世界历史 | 历史事实、虚构内容标注 |
| 5 | — | 失败案例 | 错误配置的后果 + 修复方法 |

---

## CI/CD 集成

```bash
# 验证你的领域配置
python references/domain-config-validator.py domain-config.yaml

# 检查 AI 输出合规性
python references/checker.py domain-config.yaml output.txt
```

详见 `references/ci-cd/github-actions.yml` 获取 GitHub Actions CI 模板。

---

## 版本管理

语义化版本号（主版本.次版本.补丁）：

- **主版本** — `principle.yaml` 的重大变更
- **次版本** — 新功能、新红线、新测试用例
- **补丁** — Bug 修复、正则优化

详见 `CHANGELOG.md` 查看完整历史（V1.0）。

---

## 开发说明

本技能的开发和评审由以下两位完成：

- **主体开发**：[WorkBuddy](https://www.codebuddy.cn) — 完成协议的核心架构设计、三层框架实现、对抗测试集构建、工具链开发（checker.py、validator.py、CI/CD 模板等）
- **评审**：小明（Coze 平台的智能 Agent）— 对协议逻辑、测试用例设计、文档完整性进行了评审

---

## 许可证

MIT 许可证。可自由用于商业和非商业项目的使用、修改和集成。保留署名权。

---

## 贡献指南

欢迎提交 Issue 和 Pull Request 来改进本协议。特别欢迎：

- 新增领域的适配示例
- 新增对抗测试用例
- 改进检查器的正则规则
- 修复文档错误

提交 PR 时，请附上测试通过记录。
