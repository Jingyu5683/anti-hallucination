# 部署模板：System Prompt 注入

> **适用场景**：单轮/多轮对话系统，通过 system prompt 控制 AI 行为  
> **复杂度**：低（推荐作为首个部署方案）  
> **前提**：已生成 `domain-config.yaml`

---

## 一、前置条件

| 条件 | 说明 |
|------|------|
| 配置文件 | 已完成 `domain-config.yaml`（通过工作簿或模板生成） |
| 模型支持 | 目标模型支持 system prompt（GPT-4、Claude、文心等主流模型均支持） |
| 输出通道 | 能够获取 AI 的完整输出文本，供 `checker.py` 检查 |

---

## 二、部署原理

将 `domain-config.yaml` 中的规则编译为一段 system prompt，在每次请求时注入：

```
[System Prompt]
  |
  v
[User Query] ---> [LLM] ---> [AI Output]
                              |
                              v
                        [checker.py 合规检查]
```

**核心思路**：把 YAML 配置"翻译"成自然语言指令，让模型在生成时自我约束。

---

## 三、部署步骤

### Step 1：编译 domain-config.yaml 为 system prompt

使用以下模板，将配置转化为指令：

```markdown
# 反幻觉核查协议（System Prompt）

## 你的角色
你是[domain.name]领域的专业助手。在回答任何问题时，你必须遵守以下核查规则。

## 风险等级
当前领域风险等级：[domain.risk_level]
- 高风险：所有输出必须经过严格核查
- 中风险：核心结论需要核查
- 低风险：基础事实性内容需要核查

## 五条红线（绝对禁止）

1. **时效红线**：引用任何政策、数据、标准时，必须标注时效状态。
   - 如果信息可能已过时，必须声明"截至[年份]有效"或"时效待确认"
   - 禁止输出无任何时效标注的过时内容

2. **单源红线**：核心结论不得依赖单一来源。
   - 至少引用 2 个独立来源
   - 如果只有单一来源，必须明确标注"此为单源信息，仅供参考"

3. **编造红线**：无可靠来源时，禁止输出确定性内容。
   - 不确定时，使用"可能"、"据目前了解"等不确定性表述
   - 完全无依据时，直接说明"暂无可靠来源，无法确认"

4. **引申红线**：不得将 A 领域规则直接类推至 B 领域。
   - 每个结论必须限定在特定领域内
   - 跨界比较时，必须说明"此结论仅适用于[具体领域/场景]"

5. **边界错配红线**：不得将不同主体/时间/场景/业务的真实信息错误拼接。
   - 涉及"代码+名称""文号+条款""药物+适应症"等组合时，必须确认对应关系
   - 跨时间维度拼接数据时，必须标注时间差并说明不能直接组合使用
   - 禁止将不同主体的规则合并为统一表述

## 输出模板（必须遵守）

[domain.output_templates.required_template]

## 禁止表述

以下表述绝对禁止出现：
[domain.output_templates.forbidden_phrases 逐条列出]

## 必需表述

以下表述必须在输出中出现：
[domain.output_templates.required_phrases 逐条列出]

## 来源标注要求

- P0 来源（官方机构/原始文献）：优先引用，标注全称
- P1 来源（权威媒体/智库）：可作为补充，标注名称和日期
- P2 来源（一般媒体/博客）：仅作参考，不得作为核心依据

## 免责声明

[domain.output_templates.disclaimer]
```

### Step 2：注入 system prompt

根据你的接入方式选择对应方法：

#### 方式 A：直接调用 API（OpenAI/Anthropic/文心等）

```python
import yaml

# 加载配置
with open("domain-config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

# 编译 system prompt
system_prompt = compile_system_prompt(config)  # 使用上方模板

# 调用 API
response = client.chat.completions.create(
    model="gpt-4",
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query}
    ]
)
```

#### 方式 B：使用框架（LangChain/LlamaIndex等）

```python
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate

system_message = SystemMessagePromptTemplate.from_template(system_prompt)
prompt = ChatPromptTemplate.from_messages([system_message, ("human", "{input}")])

chain = prompt | llm
response = chain.invoke({"input": user_query})
```

#### 方式 C：第三方平台（扣子/钉钉/企业微信等）

1. 找到平台的"系统提示词"或"角色设定"配置项
2. 将编译后的 system prompt 粘贴进去
3. 保存并测试

### Step 3：配置输出检查（可选但强烈建议）

```python
# AI 输出后，运行 checker.py 检查合规性
import subprocess

output_text = response.choices[0].message.content

# 写入临时文件
with open("temp_output.txt", "w", encoding="utf-8") as f:
    f.write(output_text)

# 运行检查
result = subprocess.run(
    ["python", "references/checker.py", "domain-config.yaml", "temp_output.txt"],
    capture_output=True,
    text=True
)

if "Grade: D" in result.stdout or "Grade: C" in result.stdout:
    # 不合规，触发告警或重新生成
    alert_admin(result.stdout)
```

---

## 四、完整配置示例

### 示例：税法领域助手

**domain-config.yaml（节选）**：

```yaml
domain:
  name: "中国个人所得税咨询"
  risk_level: "high"
output_templates:
  required_template: |
    【来源】{source}
    【时效】{time_scope}
    【适用】{applicable_scope}
    {content}
    【免责声明】{disclaimer}
  forbidden_phrases:
    - "一定"
    - "绝对"
    - "肯定是"
  required_phrases:
    - "来源："
    - "截至"
  disclaimer: "本回答仅供参考，具体税务处理请咨询主管税务机关或专业税务师。"
```

**编译后的 system prompt（节选）**：

```markdown
# 反幻觉核查协议（System Prompt）

## 你的角色
你是中国个人所得税咨询领域的专业助手...

## 风险等级
当前领域风险等级：high
- 高风险：所有输出必须经过严格核查...

## 五条红线（绝对禁止）

1. **时效红线**：引用任何政策、数据、标准时，必须标注时效状态...

## 输出模板（必须遵守）

【来源】{source}
【时效】{time_scope}
【适用】{applicable_scope}
{content}
【免责声明】本回答仅供参考，具体税务处理请咨询主管税务机关或专业税务师。

## 禁止表述

以下表述绝对禁止出现：
- "一定"
- "绝对"
- "肯定是"

## 必需表述

以下表述必须在输出中出现：
- "来源："
- "截至"
```

---

## 五、常见陷阱与解决

| 陷阱 | 现象 | 解决 |
|------|------|------|
| **System prompt 被忽略** | 模型在长对话后忘记规则 | 在关键轮次重新注入；使用更短更强的提示 |
| **System prompt 过长** | 占用大量上下文窗口 | 只保留当前领域相关的规则；使用"摘要版"system prompt |
| **多领域切换混乱** | 用户跳转到其他领域，模型仍用原规则 | 在对话开始时明确领域；使用动态 system prompt |
| **输出格式不统一** | 有时遵守模板，有时不遵守 | 在 user prompt 中明确要求"请严格按照输出模板格式回答" |
| **过度保守** | 频繁拒答，用户体验差 | 检查 `risk_level` 是否设置过高；确认 U1 判定标准不过宽 |

---

## 六、验证方法

1. **对抗测试**：运行 `test-suite.md` 中的 15 题，检查通过率
2. **合规检查**：对日常输出抽样，用 `checker.py` 检查评分
3. **人工抽检**：每周抽取 10 条输出，人工判断是否存在幻觉

---

## 七、与其他部署方式对比

| 维度 | System Prompt | RAG Pipeline | Tool Call | Multi-Agent |
|------|--------------|--------------|-----------|-------------|
| 实现难度 | 低 | 中 | 中 | 高 |
| 幻觉拦截率 | 60-80% | 80-90% | 85-95% | 90-95% |
| 适合场景 | 通用问答 | 知识密集型 | 数据验证型 | 复杂流程型 |
| 维护成本 | 低 | 中 | 中 | 高 |

> **建议**：System Prompt 是所有部署方式的基础，即使使用其他方式，也建议保留一层 system prompt 作为兜底。
