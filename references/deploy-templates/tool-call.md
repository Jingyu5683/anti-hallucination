# 部署模板：Tool Call / Function Calling 集成

> **适用场景**：需要调用外部工具（API、数据库、搜索引擎）验证信息的场景  
> **复杂度**：中  
> **前提**：模型支持 function calling（GPT-4、Claude 3、Gemini 等）

---

## 一、前置条件

| 条件 | 说明 |
|------|------|
| 模型支持 | 目标模型支持 function calling / tool use |
| 验证工具 | 至少一个可调用的事实验证工具（搜索引擎、数据库、官方 API） |
| 工具描述 | 已编写清晰的工具 schema（名称、参数、返回值） |
| 配置文件 | 已生成 `domain-config.yaml` |

---

## 二、部署原理

将"事实核查"封装为可调用的工具，让模型自主决定是否调用：

```
[User Query]
    |
    v
[LLM 分析] ---> "需要验证时效？" ---> [调用时效检查工具]
    |                                     |
    |---> "需要验证来源？" ---> [调用来源验证工具]
    |                                     |
    |---> "需要搜索最新信息？" ---> [调用搜索工具]
    |                                     |
    v                                     v
[工具返回结果] ----------------------> [LLM 重新生成]
                                              |
                                              v
                                        [checker.py 检查]
```

**核心思路**：把"核查"从被动规则变成主动工具，让模型在不确定时自动求助外部验证。

---

## 三、部署步骤

### Step 1：定义核查工具集

根据 `domain-config.yaml` 中的红线，定义对应的验证工具：

#### 工具 1：时效验证工具

```json
{
  "name": "verify_timeliness",
  "description": "验证指定政策/法规/标准的当前时效状态。当用户询问的内容可能有时效性时调用。",
  "parameters": {
    "type": "object",
    "properties": {
      "policy_name": {
        "type": "string",
        "description": "政策/法规的名称或关键词"
      },
      "original_effective_date": {
        "type": "string",
        "description": "原政策的生效日期（如已知）"
      }
    },
    "required": ["policy_name"]
  }
}
```

**工具实现示例**：

```python
def verify_timeliness(policy_name: str, original_effective_date: str = None):
    """
    查询官方数据库或搜索引擎，返回政策的当前时效状态
    """
    # 实际实现：调用官方 API 或搜索
    result = search_official_db(policy_name)
    
    return {
        "status": result["status"],  # "有效" / "已失效" / "已修订" / "未知"
        "current_version": result.get("current_version"),
        "effective_date": result.get("effective_date"),
        "expiry_date": result.get("expiry_date"),
        "source_url": result.get("source_url"),
        "verification_time": datetime.now().isoformat()
    }
```

#### 工具 2：来源验证工具

```json
{
  "name": "verify_source",
  "description": "验证某个来源是否真实存在、是否权威。当 AI 想引用某个来源时调用。",
  "parameters": {
    "type": "object",
    "properties": {
      "source_name": {
        "type": "string",
        "description": "来源名称或标题"
      },
      "source_type": {
        "type": "string",
        "enum": ["政策文件", "法律法规", "学术论文", "新闻报道", "其他"]
      }
    },
    "required": ["source_name"]
  }
}
```

#### 工具 3：事实搜索工具

```json
{
  "name": "search_fact",
  "description": "搜索最新的事实性信息。当内部知识可能过时时调用。",
  "parameters": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "搜索关键词"
      },
      "time_range": {
        "type": "string",
        "enum": ["最近一年", "最近三年", "全部"],
        "description": "时间范围"
      }
    },
    "required": ["query"]
  }
}
```

#### 工具 4：跨界适用性检查工具

```json
{
  "name": "check_applicability",
  "description": "检查某个规则是否适用于特定场景/区域/人群。当可能涉及跨界类推时调用。",
  "parameters": {
    "type": "object",
    "properties": {
      "rule_description": {
        "type": "string",
        "description": "规则的描述"
      },
      "target_scenario": {
        "type": "string",
        "description": "目标场景/区域/人群"
      }
    },
    "required": ["rule_description", "target_scenario"]
  }
}
```

### Step 2：在 system prompt 中声明工具

```python
tools = [
    {"type": "function", "function": verify_timeliness_schema},
    {"type": "function", "function": verify_source_schema},
    {"type": "function", "function": search_fact_schema},
    {"type": "function", "function": check_applicability_schema}
]

system_prompt = """
你是专业助手。在回答问题时，如果涉及以下内容，你必须调用相应工具验证：

1. **时效性内容**（政策、法规、标准）→ 调用 verify_timeliness
2. **引用来源时** → 调用 verify_source 确认来源真实存在
3. **不确定的最新信息** → 调用 search_fact 搜索验证
4. **可能跨界类推时** → 调用 check_applicability 确认适用性

规则：
- 如果工具返回"已失效"，必须告知用户并提供最新版本（如有）
- 如果工具返回"未知"，必须说明"时效状态无法确认"
- 如果工具验证失败，不得编造结果
"""

response = client.chat.completions.create(
    model="gpt-4",
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query}
    ],
    tools=tools,
    tool_choice="auto"  # 让模型自主决定是否调用
)
```

### Step 3：处理工具调用循环

```python
def process_with_tools(user_query, max_iterations=5):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query}
    ]
    
    for i in range(max_iterations):
        response = client.chat.completions.create(
            model="gpt-4",
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )
        
        message = response.choices[0].message
        
        # 如果没有工具调用，直接返回结果
        if not message.tool_calls:
            return message.content
        
        # 处理工具调用
        messages.append(message)  # 添加 assistant 的 tool_call 请求
        
        for tool_call in message.tool_calls:
            function_name = tool_call.function.name
            function_args = json.loads(tool_call.function.arguments)
            
            # 调用实际函数
            if function_name == "verify_timeliness":
                result = verify_timeliness(**function_args)
            elif function_name == "verify_source":
                result = verify_source(**function_args)
            elif function_name == "search_fact":
                result = search_fact(**function_args)
            elif function_name == "check_applicability":
                result = check_applicability(**function_args)
            
            # 将工具结果返回给模型
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": function_name,
                "content": json.dumps(result, ensure_ascii=False)
            })
    
    # 超过最大迭代次数
    return "[ERROR] 工具调用次数超过限制，请简化问题或人工介入"
```

### Step 4：输出后检查

```python
output = process_with_tools(user_query)

# 保存并检查
with open("tool_call_output.txt", "w", encoding="utf-8") as f:
    f.write(output)

result = subprocess.run(
    ["python", "references/checker.py", "domain-config.yaml", "tool_call_output.txt"],
    capture_output=True,
    text=True
)
```

---

## 四、完整配置示例

### 示例：政策查询助手（带工具调用）

**用户问题**："2023年个税专项附加扣除标准是多少？"

**模型思考过程**：
1. 这个问题涉及时效性政策
2. 我需要调用 `verify_timeliness` 确认当前标准

**工具调用**：
```json
{
  "name": "verify_timeliness",
  "arguments": {
    "policy_name": "个人所得税专项附加扣除标准",
    "original_effective_date": "2019-01-01"
  }
}
```

**工具返回**：
```json
{
  "status": "已修订",
  "current_version": "2023年修订版",
  "effective_date": "2023-01-01",
  "expiry_date": null,
  "source_url": "https://www.chinatax.gov.cn/...",
  "verification_time": "2024-01-15T10:30:00"
}
```

**模型重新生成**：
```markdown
【来源】国家税务总局 | 2023年修订版
【时效】原2018年标准已修订，以下为2023年起执行的标准
【适用】中国大陆

根据2023年修订后的《个人所得税专项附加扣除标准》：
- 子女教育：每个子女每月2000元（提高至2000元）
- 继续教育：每月400元
- 大病医疗：最高80000元/年
- 住房贷款利息：每月1000元
- 住房租金：每月800-1500元（按城市）
- 赡养老人：每月2000元
- 3岁以下婴幼儿照护：每月2000元（新增）

【时效标注】以上标准为2023年1月1日起执行，截至本回答时仍有效。
如后续有调整，请以国家税务总局最新公告为准。

【免责声明】本回答仅供参考...
```

---

## 五、常见陷阱与解决

| 陷阱 | 现象 | 解决 |
|------|------|------|
| **模型不调用工具** | 模型自信地直接回答，跳过验证 | 将 `tool_choice` 设为 `"required"`；在 system prompt 中强调"必须验证" |
| **工具调用参数错误** | 模型传错参数导致工具报错 | 优化工具 schema 描述；添加参数示例；实现参数校验和重试 |
| **工具返回慢** | 用户等待时间过长 | 异步调用；设置超时；先返回"正在验证"提示 |
| **工具结果与模型知识冲突** | 工具说 A，模型知识说是 B | 以工具结果为准；在输出中说明"经查询，最新情况为..." |
| **无限工具循环** | 模型反复调用工具，不终止 | 设置 `max_iterations`；在 prompt 中要求"最多验证 3 次" |
| **工具不可用时的降级** | 外部 API 故障，模型开始编造 | 工具返回错误时，要求模型说明"验证服务暂不可用" |

---

## 六、与 RAG Pipeline 的协同

Tool Call 与 RAG 可以结合使用：

| 场景 | 使用 RAG | 使用 Tool Call |
|------|---------|---------------|
| 查询已知文档中的规则 | ✅ 检索内部知识库 | ❌ |
| 验证政策的当前时效状态 | ❌（知识库可能过时） | ✅ 调用官方 API |
| 确认来源是否真实存在 | ❌ | ✅ 搜索/数据库验证 |
| 获取最新新闻/数据 | ❌ | ✅ 实时搜索 |
| 检查跨界适用性 | ❌ | ✅ 专业数据库查询 |

**推荐架构**：
```
User Query
    |
    v
[RAG 检索] ---> 获取背景知识
    |
    v
[LLM + Tool Calling] ---> 验证时效/来源/适用性
    |
    v
[整合输出] ---> checker.py 检查
```

---

## 七、验证方法

1. **工具调用覆盖率**：统计 100 条查询中，涉及时效/来源的问题有多少比例调用了工具
2. **工具结果使用率**：检查模型是否真正使用了工具返回的结果（而非忽略）
3. **误报率**：检查模型在不必要的情况下是否过度调用工具
4. **对抗测试**：运行 `test-suite.md` 中的 A 类（时效陷阱）题目，检查工具是否被正确触发
