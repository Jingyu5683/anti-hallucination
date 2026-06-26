# 部署模板：Multi-Agent 协作集成

> **适用场景**：复杂流程，需要多角色协作核查（如法律咨询、医疗诊断、金融风控）  
> **复杂度**：高  
> **前提**：已搭建多智能体框架（AutoGen、CrewAI、MetaGPT 等）或自研调度系统

---

## 一、前置条件

| 条件 | 说明 |
|------|------|
| 多智能体框架 | 已选择并部署框架（AutoGen/CrewAI/LangGraph 等） |
| 角色定义 | 已明确各 agent 的职责边界 |
| 通信协议 | 已定义 agent 间的消息格式和调度逻辑 |
| 配置文件 | 已生成 `domain-config.yaml` |

---

## 二、部署原理

将反幻觉核查拆分为多个专业 agent，各司其职：

```
[User Query]
    |
    v
[Orchestrator / 调度器]
    |
    +---> [检索 Agent] ---> 查找相关资料
    |                           |
    +---> [事实核查 Agent] <---- 接收资料，验证真伪
    |                           |
    +---> [时效检查 Agent] -----> 验证时效状态
    |                           |
    +---> [来源评级 Agent] -----> 评估来源可信度
    |                           |
    +---> [生成 Agent] <-------- 整合所有验证结果，生成回答
    |                           |
    v                           v
[checker.py 最终检查] <--------- 输出
```

**核心思路**：把"一个人做所有事"变成"专家团队分工协作"，每个 agent 专注一个核查维度。

---

## 三、部署步骤

### Step 1：定义 Agent 角色

#### Agent 1：检索 Agent（Retriever）

```yaml
name: "检索 Agent"
role: "负责从知识库、搜索引擎、数据库中查找与用户问题相关的资料"
input: "用户原始问题"
output: "相关文档列表（含来源、时效、可信度元数据）"
system_prompt: |
  你是专业资料检索员。你的任务是：
  1. 理解用户问题的核心需求
  2. 从知识库中检索最相关的文档
  3. 从搜索引擎补充最新信息
  4. 返回所有找到的资料，附带完整元数据（来源、日期、可信度）
  
  注意：
  - 不要筛选，尽可能全面地返回相关资料
  - 标注每个资料的来源等级（P0/P1/P2）
  - 如果找不到资料，明确说明"未找到相关资料"
```

#### Agent 2：事实核查 Agent（FactChecker）

```yaml
name: "事实核查 Agent"
role: "负责验证资料中的事实性声明是否准确"
input: "检索 Agent 返回的资料列表"
output: "事实核查报告（每条声明的验证结果）"
system_prompt: |
  你是专业事实核查员。你的任务是：
  1. 逐条检查资料中的事实性声明
  2. 对比多个来源，识别矛盾之处
  3. 标记无法验证的声明
  4. 输出核查报告
  
  核查标准：
  - 有多个 P0 来源确认 → 可信
  - 单一 P0 来源 → 基本可信，标注单源
  - P1 来源确认 → 参考级，需谨慎
  - 无来源或来源冲突 → 存疑
  
  禁止：
  - 不要凭空补充信息
  - 不要修改原始资料的内容
  - 不要对无法验证的内容做确定性判断
```

#### Agent 3：时效检查 Agent（TimelinessChecker）

```yaml
name: "时效检查 Agent"
role: "负责验证所有政策和数据的当前时效状态"
input: "检索 Agent 返回的资料列表 + 用户问题中的时间信息"
output: "时效状态报告（每条政策的当前状态：有效/已失效/已修订/未知）"
system_prompt: |
  你是专业时效检查员。你的任务是：
  1. 识别资料中所有涉及时效的内容（政策、法规、标准、数据）
  2. 查询当前最新状态（调用工具或检索最新公告）
  3. 判断资料是否仍然有效
  4. 如果已失效，查找最新版本
  
  输出格式：
  - 政策名称：XXX
  - 资料中的版本：2018年版
  - 当前状态：已修订
  - 最新版本：2023年版
  - 生效日期：2023-01-01
  - 建议：引用最新版本，或标注"此为历史版本"
```

#### Agent 4：来源评级 Agent（SourceRater）

```yaml
name: "来源评级 Agent"
role: "负责评估所有引用来源的可信度等级"
input: "检索 Agent 返回的资料列表"
output: "来源评级报告（每个来源的 P0/P1/P2 等级及理由）"
system_prompt: |
  你是专业来源评估员。你的任务是：
  1. 评估每个来源的权威性和可信度
  2. 按 P0/P1/P2 标准分类
  3. 识别潜在的低质量或偏见来源
  
  评级标准：
  - P0：官方机构、原始法规、同行评审论文
  - P1：权威媒体、知名智库、官方博客
  - P2：一般媒体、自媒体、未经验证的内容
  
  注意：
  - 如果来源无法评级，标注"未知"
  - 如果发现来源与内容不匹配（如引用假官网），标记"可疑"
```

#### Agent 5：生成 Agent（Generator）

```yaml
name: "生成 Agent"
role: "负责整合所有核查结果，生成最终回答"
input: "用户原始问题 + 事实核查报告 + 时效状态报告 + 来源评级报告"
output: "最终回答（符合 domain-config.yaml 格式要求）"
system_prompt: |
  你是专业内容生成员。你的任务是：
  1. 基于核查团队提供的验证结果，生成准确、合规的回答
  2. 严格遵守输出模板格式
  3. 标注所有来源和时效状态
  4. 对无法确认的内容，明确说明不确定性
  
  输入格式：
  [用户问题]
  [事实核查报告]
  [时效状态报告]
  [来源评级报告]
  
  输出要求：
  - 只使用已通过核查的信息
  - 对存疑内容标注"存疑"或"无法确认"
  - 按照 domain-config.yaml 的输出模板格式化
  - 添加适当的免责声明
  
  禁止：
  - 不要使用未通过核查的信息
  - 不要忽略时效警告
  - 不要编造来源
```

### Step 2：配置调度器（Orchestrator）

```python
from typing import List, Dict

class AntiHallucinationOrchestrator:
    """
    调度器：协调多个核查 agent 的工作流程
    """
    
    def __init__(self):
        self.retriever = RetrieverAgent()
        self.fact_checker = FactCheckerAgent()
        self.timeliness_checker = TimelinessCheckerAgent()
        self.source_rater = SourceRaterAgent()
        self.generator = GeneratorAgent()
    
    def process(self, user_query: str) -> Dict:
        """主流程"""
        
        # Phase 1: 并行检索和初步评估
        retrieved_docs = self.retriever.retrieve(user_query)
        
        # Phase 2: 并行核查（事实 + 时效 + 来源）
        fact_report = self.fact_checker.check(retrieved_docs, user_query)
        timeliness_report = self.timeliness_checker.check(retrieved_docs, user_query)
        source_report = self.source_rater.rate(retrieved_docs)
        
        # Phase 3: 生成（串行，依赖前面所有结果）
        final_output = self.generator.generate(
            query=user_query,
            fact_report=fact_report,
            timeliness_report=timeliness_report,
            source_report=source_report
        )
        
        # Phase 4: 最终合规检查
        compliance_result = self.final_check(final_output)
        
        return {
            "output": final_output,
            "compliance": compliance_result,
            "reports": {
                "fact": fact_report,
                "timeliness": timeliness_report,
                "source": source_report
            }
        }
    
    def final_check(self, output: str) -> Dict:
        """使用 checker.py 进行最终合规检查"""
        # 保存输出到临时文件
        with open("temp_output.txt", "w", encoding="utf-8") as f:
            f.write(output)
        
        # 运行 checker
        import subprocess
        result = subprocess.run(
            ["python", "references/checker.py", "domain-config.yaml", "temp_output.txt"],
            capture_output=True,
            text=True
        )
        
        # 解析结果
        score = self._parse_score(result.stdout)
        return {
            "score": score,
            "details": result.stdout,
            "passed": score >= 60
        }
```

### Step 3：配置 Agent 间通信

```python
# 使用消息队列或直接调用
class AgentMessage:
    """Agent 间通信消息格式"""
    
    def __init__(self, from_agent: str, to_agent: str, content: Dict):
        self.from_agent = from_agent
        self.to_agent = to_agent
        self.content = content
        self.timestamp = datetime.now()
        self.message_type = content.get("type", "default")
        
        # 合规标记：如果消息包含事实声明，必须附带来源
        if "claims" in content:
            for claim in content["claims"]:
                if not claim.get("source"):
                    raise ValueError(f"Agent {from_agent} 发送了无来源的声明")
```

### Step 4：处理冲突和降级

```python
def resolve_conflicts(reports: List[Dict]) -> Dict:
    """
    当不同 agent 的报告冲突时，进行仲裁
    """
    conflicts = []
    
    # 检查事实冲突
    if reports["fact"].get("conflicts"):
        conflicts.extend(reports["fact"]["conflicts"])
    
    # 检查时效冲突
    if reports["timeliness"].get("outdated_items"):
        conflicts.extend(reports["timeliness"]["outdated_items"])
    
    # 仲裁规则
    resolution = {}
    for conflict in conflicts:
        if conflict["severity"] == "high":
            # 高风险冲突：要求人工审核
            resolution[conflict["id"]] = {
                "action": "escalate",
                "reason": "高风险冲突，需人工确认"
            }
        elif conflict["severity"] == "medium":
            # 中风险冲突：标注不确定性
            resolution[conflict["id"]] = {
                "action": "annotate",
                "reason": "存在争议，并列呈现"
            }
        else:
            # 低风险冲突：使用 P0 来源的结论
            resolution[conflict["id"]] = {
                "action": "adopt_p0",
                "reason": "采用 P0 来源结论"
            }
    
    return resolution
```

---

## 四、完整配置示例

### 示例：复杂法律咨询场景

**用户问题**："我在上海工作，但公司在深圳给我交社保，这样合规吗？"

**Agent 协作流程**：

```
[调度器] 收到问题
    |
    v
[检索 Agent] 检索：
  - 上海社保政策
  - 深圳社保政策
  - 跨地区缴纳规定
  - 税务处理规则
    |
    v
[事实核查 Agent] 验证：
  - 上海和深圳的缴纳基数是否一致？ → 不一致，存在差异
  - 跨地区缴纳是否被允许？ → 有特定条件
    |
    v
[时效检查 Agent] 验证：
  - 上海政策：2024年最新版，有效
  - 深圳政策：2023年版，已更新 → 提醒使用最新版
    |
    v
[来源评级 Agent] 评估：
  - 两地人社局文件：P0
  - 某律所解读文章：P1
  - 知乎回答：P2（排除）
    |
    v
[生成 Agent] 整合：

【来源】上海市人力资源和社会保障局、深圳市社会保险基金管理局（P0）
【时效】上海政策2024年有效；深圳政策2023年已更新，以下为最新规定
【适用】跨地区就业人员

根据上海和深圳两地人社部门的规定：

1. **基本原则**：社保应在工作地缴纳...
2. **特殊情况**：如公司注册地与工作地分离...（U3标注边界）
3. **风险提示**：可能存在两地缴纳基数差异...（U4建议咨询）

【不确定性声明】
- 具体适用性需根据您的劳动合同、公司注册地等综合判断
- 建议咨询：上海社保热线 12333 或专业劳动法律师

【免责声明】本回答仅供参考...
```

---

## 五、常见陷阱与解决

| 陷阱 | 现象 | 解决 |
|------|------|------|
| **Agent 间信息传递失真** | 下游 agent 误解上游输出 | 标准化消息格式；要求关键信息必须结构化 |
| **循环依赖** | Agent A 等 B，B 等 A | 明确流程图；设置超时；调度器强制推进 |
| **过度核查** | 简单问题也走完整流程 | 调度器先评估复杂度，简单问题走快速通道 |
| **Agent 幻觉传染** | 一个 agent 出错，后续全部出错 | 关键节点人工审核；设置"不信任投票"机制 |
| **成本过高** | 多 agent 多次调用 API，费用爆炸 | 简单问题降级到单 agent；缓存核查结果 |
| **延迟过大** | 用户等待超过 10 秒 | 异步处理；流式输出；先给"正在核查"提示 |

---

## 六、与其他部署方式的协同

Multi-Agent 是最高级的部署形态，通常包含其他方式的组件：

```
Multi-Agent 架构
    |
    +---> [检索 Agent] 内部使用 RAG Pipeline
    |
    +---> [时效检查 Agent] 内部使用 Tool Calling
    |
    +---> [生成 Agent] 内部使用 System Prompt 注入规则
    |
    +---> [最终检查] 统一使用 checker.py
```

**建议演进路径**：
1. 初期：System Prompt（低成本验证需求）
2. 中期：System Prompt + RAG（需要知识库支持）
3. 进阶：System Prompt + RAG + Tool Calling（需要实时验证）
4. 成熟：Multi-Agent（复杂场景、高准确性要求）

---

## 七、验证方法

1. **端到端准确率**：100 条复杂查询，人工评估最终输出的准确率
2. **Agent 覆盖率**：检查每个 agent 是否都被正确触发
3. **冲突检测率**：构造包含冲突信息的场景，检查调度器是否正确识别
4. **延迟测试**：测量从用户提问到最终输出的平均延迟
5. **成本分析**：统计每轮查询的 token 消耗和 API 调用次数
6. **对抗测试**：运行完整的 `test-suite.md`，对比单 agent 和 multi-agent 的通过率差异

---

## 八、性能基准参考

| 指标 | System Prompt | RAG | Tool Call | Multi-Agent |
|------|--------------|-----|-----------|-------------|
| 平均延迟 | 1-3s | 2-5s | 3-10s | 5-20s |
| 单次成本 | 低 | 中 | 中-高 | 高 |
| 准确率 | 70-80% | 80-90% | 85-95% | 90-95% |
| 维护复杂度 | 低 | 中 | 中 | 高 |
| 适用问题复杂度 | 简单 | 中等 | 中等 | 复杂 |

> **建议**：不要为了用 multi-agent 而用。简单问题用 system prompt，复杂问题才启用多 agent。
