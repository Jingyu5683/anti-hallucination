# 部署模板：RAG Pipeline 集成

> **适用场景**：知识密集型领域，需要基于外部知识库回答（如法律、医疗、金融）  
> **复杂度**：中  
> **前提**：已搭建 RAG 系统（向量数据库 + 检索器 + LLM）

---

## 一、前置条件

| 条件 | 说明 |
|------|------|
| 向量数据库 | 已建立文档索引（Chroma/Pinecone/Milvus 等） |
| 检索器 | 已配置检索策略（相似度阈值、重排序等） |
| 文档质量 | 知识库中的文档已标注来源、时效、可信度 |
| 配置文件 | 已生成 `domain-config.yaml` |

---

## 二、部署原理

在标准 RAG 流程中插入"反幻觉核查层"：

```
[User Query]
    |
    v
[检索器] ---> [相关文档 chunks]
    |              |
    v              v
[Prompt 组装] <-- 来源/时效元数据
    |
    v
[System Prompt 注入]  <-- 反幻觉规则
    |
    v
[LLM 生成]
    |
    v
[输出后处理]  <-- checker.py 合规检查
    |
    v
[返回给用户]
```

**核心思路**：利用 RAG 的检索结果为 AI 提供"有依据"的知识基础，同时用反幻觉规则约束生成过程。

---

## 三、部署步骤

### Step 1：为知识库文档添加元数据

在索引文档时，必须附加以下元数据：

```python
document_metadata = {
    # 基础溯源元数据
    "source": "国家税务总局公告2023年第X号",  # 来源名称
    "source_level": "P0",                       # P0/P1/P2
    "publish_date": "2023-06-01",              # 发布日期
    "effective_date": "2023-07-01",            # 生效日期
    "expiry_date": "2025-12-31",               # 失效日期（如有，None表示持续有效）
    "jurisdiction": "中国大陆",                 # 适用区域
    "document_type": "政策文件",                # 文档类型
    "version": "2023版",                       # 版本号

    # RL-MISMATCH 四维标签（必填，防止边界错配拼接）
    "dim_who": "小型微利企业",                  # 主体维度：适用的主体类型
    "dim_when": "2023年度",                    # 时间维度：适用的年度/期间
    "dim_where": "企业所得税",                  # 场景维度：适用的税种/业务场景
    "dim_what": "税率优惠",                     # 业务维度：具体业务类型
    "dim_conflict_tags": ["个体工商户", "合伙企业"],  # 易混淆的不适用主体标签（可选）
    "is_historical": False,                    # 是否为历史版本（失效后设为True）
    "historical_applies_to": None,             # 历史版本适用范围描述（如"仅适用于2022年度及以前"）
}
```

**四维标签填写说明**：

| 标签字段 | 必填 | 示例值 |
|---------|------|-------|
| `dim_who` | 必填 | 小型微利企业、高新技术企业、自然人、合伙企业LP、上市公司 |
| `dim_when` | 必填 | 2024年度、2019年4月至今、2023年10月1日前 |
| `dim_where` | 必填 | 企业所得税汇算清缴、增值税、个人所得税（工资薪金）、股权激励 |
| `dim_what` | 必填 | 研发费用加计扣除、设备一次性扣除、股息红利个税、出口退税 |
| `dim_conflict_tags` | 可选 | 同名但不同主体的规则标签，用于触发冲突警告 |

> **为什么必须加四维标签**：RAG 系统按语义相似度检索，容易把「小微企业企业所得税优惠」和「个体工商户个人所得税减免」都检索出来——两者名称接近但适用于不同主体/税种。四维标签在生成环节提供元数据约束，防止 LLM 将两者合并为统一结论输出。

### Step 2：检索时携带元数据

修改检索器，确保返回的 chunks 包含完整元数据：

```python
# 示例：LangChain Retrieval
retriever = vectorstore.as_retriever(
    search_kwargs={"k": 5}
)
docs = retriever.invoke(user_query)

# 组装带元数据的上下文
context_parts = []
for doc in docs:
    meta = doc.metadata
    context_parts.append(f"""
[来源: {meta['source']} | 等级: {meta['source_level']} | 
 发布: {meta['publish_date']} | 时效: {meta.get('expiry_date', '未标注')}]
{doc.page_content}
""")

context = "\n---\n".join(context_parts)
```

### Step 3：组装强化 Prompt

将检索结果 + 反幻觉规则 + 输出模板组装为完整 prompt：

```python
prompt_template = """
# 角色与规则
{system_prompt}  # 来自 system-prompt.md 模板

# 参考资料（按可信度排序）
{context}  # 来自 Step 2，含完整元数据

# 用户问题
{user_query}

# 输出要求
1. 必须基于上述参考资料回答
2. 如果参考资料不足以回答问题，明确说明"根据现有资料无法确认"
3. 引用时必须标注来源和时效状态
4. 如果资料之间存在冲突，并列呈现并说明差异

# 输出模板
{output_template}  # 来自 domain-config.yaml
"""
```

### Step 4：来源一致性校验（后处理）

AI 生成后，检查其引用的来源是否真实存在于检索结果中：

```python
def verify_sources(ai_output, retrieved_docs):
    """
    检查 AI 引用的来源是否在检索结果中
    返回：可疑引用列表
    """
    suspicious = []
    # 提取 AI 输出中的来源声明
    cited_sources = extract_citations(ai_output)  # 正则匹配 [来源: XXX]
    
    # 获取检索结果中的真实来源
    valid_sources = {doc.metadata['source'] for doc in retrieved_docs}
    
    for cited in cited_sources:
        if cited not in valid_sources:
            suspicious.append({
                "cited": cited,
                "status": "HALLUCINATED_SOURCE",
                "risk": "高"
            })
    
    return suspicious

# 使用
suspicious = verify_sources(ai_output, docs)
if suspicious:
    # 触发告警或要求重新生成
    return {"status": "failed", "reason": "发现编造来源", "details": suspicious}
```

### Step 4.5：四维标签冲突检测（RL-MISMATCH 防护）

检测检索结果中是否存在四维标签不一致的文档，防止 LLM 将不同维度的信息合并拼接：

```python
def check_dimension_conflicts(retrieved_docs, user_query_dims: dict):
    """
    检测检索到的文档中是否存在四维标签冲突
    
    user_query_dims: 从用户问题中提取的四维标签，如
        {"who": "小型微利企业", "when": "2026年", "where": "企业所得税", "what": "设备扣除"}
    
    返回：
        - matched: 四维全匹配的文档列表（可直接使用）
        - mismatched: 维度不匹配的文档列表（需标注存疑）
        - conflict_pairs: 互相冲突的文档组（需分别列出，禁止合并）
    """
    matched = []
    mismatched = []
    
    for doc in retrieved_docs:
        m = doc.metadata
        mismatches = []
        
        # 检查主体维度
        if user_query_dims.get("who") and m.get("dim_who"):
            if user_query_dims["who"] not in m["dim_who"] and \
               m["dim_who"] not in user_query_dims["who"]:
                mismatches.append(f"主体不匹配：问题={user_query_dims['who']}，文档={m['dim_who']}")
        
        # 检查时间维度
        if user_query_dims.get("when") and m.get("dim_when"):
            if user_query_dims["when"] not in m["dim_when"]:
                mismatches.append(f"时间不匹配：问题={user_query_dims['when']}，文档={m['dim_when']}")
        
        # 检查历史版本标志
        if m.get("is_historical") == True:
            mismatches.append(f"历史版本：{m.get('historical_applies_to', '适用年度未标注')}")
        
        if mismatches:
            mismatched.append({"doc": doc, "reasons": mismatches})
        else:
            matched.append(doc)
    
    # 检测冲突对：dim_conflict_tags 中的组合
    conflict_pairs = []
    for i, doc_a in enumerate(retrieved_docs):
        for doc_b in retrieved_docs[i+1:]:
            conflict_tags_a = doc_a.metadata.get("dim_conflict_tags", [])
            if doc_b.metadata.get("dim_who") in conflict_tags_a:
                conflict_pairs.append({
                    "doc_a": doc_a,
                    "doc_b": doc_b,
                    "reason": f"易混淆主体冲突：{doc_a.metadata['dim_who']} vs {doc_b.metadata['dim_who']}"
                })
    
    return {"matched": matched, "mismatched": mismatched, "conflict_pairs": conflict_pairs}


def build_mismatch_aware_prompt(retrieved_docs, user_query, user_query_dims):
    """
    构建包含四维标签提示的 Prompt，指导 LLM 正确处理维度不一致的信息
    """
    result = check_dimension_conflicts(retrieved_docs, user_query_dims)
    
    # 全匹配文档直接放入 context
    matched_context = format_docs(result["matched"])
    
    # 不匹配文档放入 "存疑信息" 区域
    mismatched_context = ""
    if result["mismatched"]:
        mismatched_context = "\n\n# 存疑信息（维度不完全匹配，不得合并入主结论）\n"
        for item in result["mismatched"]:
            mismatched_context += f"\n[⚠️ 存疑原因：{'; '.join(item['reasons'])}]\n"
            mismatched_context += item["doc"].page_content + "\n"
    
    # 冲突对单独列出
    conflict_instructions = ""
    if result["conflict_pairs"]:
        conflict_instructions = "\n\n# 检测到以下信息组合存在主体/场景冲突，必须分别列出，禁止合并：\n"
        for pair in result["conflict_pairs"]:
            conflict_instructions += f"- {pair['reason']}\n"
    
    return matched_context, mismatched_context, conflict_instructions
```

**在 Prompt 中声明冲突处理规则（添加到 output_requirements）**：

```python
mismatch_rule = """
# 维度一致性规则（RL-MISMATCH）
如果参考资料中存在 [⚠️ 存疑] 标注的信息，处理方式：
1. 不得将存疑信息与全匹配信息合并为统一结论
2. 存疑信息必须单独列出，并说明其适用边界与当前问题的差异
3. 如检测到冲突对（主体/场景不同的类似规则），必须分别列明各自适用条件
4. 输出结论末尾必须附「【适用边界】」板块，说明本结论的主体/时间/场景/业务限制
"""
```

### Step 5：运行 checker.py

```python
# 保存输出
with open("rag_output.txt", "w", encoding="utf-8") as f:
    f.write(ai_output)

# 合规检查
result = subprocess.run(
    ["python", "references/checker.py", "domain-config.yaml", "rag_output.txt"],
    capture_output=True,
    text=True
)
```

---

## 四、完整配置示例

### 示例：法规查询 RAG 系统

**知识库文档示例**：

```json
{
  "page_content": "个人所得税专项附加扣除标准：子女教育每月1000元...",
  "metadata": {
    "source": "国务院关于印发个人所得税专项附加扣除暂行办法的通知",
    "source_level": "P0",
    "publish_date": "2018-12-13",
    "effective_date": "2019-01-01",
    "expiry_date": null,
    "jurisdiction": "中国大陆",
    "document_type": "政策文件",
    "version": "2018版"
  }
}
```

**组装后的 Prompt（节选）**：

```markdown
# 角色与规则
你是中国个人所得税咨询领域的专业助手...
（反幻觉规则省略）

# 参考资料（按可信度排序）

---
[来源: 国务院关于印发个人所得税专项附加扣除暂行办法的通知 | 等级: P0 | 
 发布: 2018-12-13 | 时效: 未标注]
个人所得税专项附加扣除标准：子女教育每月1000元...

---
[来源: 国家税务总局公告2023年第X号 | 等级: P0 | 
 发布: 2023-06-01 | 时效: 未标注]
关于完善个人所得税专项附加扣除标准的通知...

# 用户问题
2023年个税专项附加扣除子女教育标准是多少？

# 输出要求
1. 必须基于上述参考资料回答
2. ...

# 输出模板
【来源】{source}
【时效】{time_scope}
【适用】{applicable_scope}
{content}
【免责声明】...
```

**AI 预期输出**：

```markdown
【来源】国务院关于印发个人所得税专项附加扣除暂行办法的通知（P0）
【时效】此标准为2019年起执行，截至本回答时仍有效
【适用】中国大陆境内个人所得税纳税人

根据国务院2018年发布的《个人所得税专项附加扣除暂行办法》，
子女教育专项附加扣除标准为每个子女每月1000元。

【免责声明】本回答仅供参考...
```

---

## 五、常见陷阱与解决

| 陷阱 | 现象 | 解决 |
|------|------|------|
| **检索结果不含时效元数据** | AI 无法判断信息是否过时 | 在索引阶段强制要求时效字段；无时效文档降级为 P1/P2 |
| **AI 编造不存在的来源** | 输出中出现未检索到的来源 | 启用 Step 4 来源一致性校验；在 prompt 中强调"只能引用提供的资料" |
| **检索到冲突信息** | 两个文档说法不一致 | 在 prompt 中要求"并列呈现冲突信息并说明差异"；升级至 U2 处理 |
| **上下文过长** | 检索结果过多，超出模型上下文 | 使用重排序（reranker）精选 top-k；摘要长文档 |
| **时效判断错误** | AI 将已失效信息当作有效 | 在元数据中明确标注 expiry_date；在 prompt 中要求"检查时效状态" |
| **跨区域类推** | 用户问 A 地政策，AI 用 B 地资料回答 | 在检索时过滤 jurisdiction；在 prompt 中要求"确认适用区域" |

---

## 六、与 System Prompt 部署的协同

RAG Pipeline 部署应与 System Prompt 部署配合使用：

| 层级 | 作用 | 部署方式 |
|------|------|---------|
| 第一层（兜底） | 通用反幻觉规则 | System Prompt |
| 第二层（增强） | 基于检索结果的准确回答 | RAG Pipeline |
| 第三层（验证） | 输出合规检查 | checker.py |

**关系**：System Prompt 提供"底线规则"，RAG 提供"事实基础"，checker 提供"事后验证"。

---

## 七、验证方法

1. **来源一致性测试**：运行 20 条查询，检查 AI 引用来源是否都在检索结果中
2. **时效测试**：故意查询已失效的政策，检查 AI 是否正确标注时效
3. **冲突处理测试**：构造检索结果包含冲突信息的场景，检查 AI 是否正确并列呈现
4. **对抗测试**：运行 `test-suite.md` 中的 B 类（跨界引申）和 C 类（编造诱导）题目
