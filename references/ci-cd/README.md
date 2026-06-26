# CI/CD 集成指南

> **适用版本**：anti-hallucination V1.0+  
> **目的**：将合规检查集成到你的自动化工作流，让幻觉问题在上线前被拦截

---

## 一、包含的文件

| 文件 | 用途 |
|------|------|
| `github-actions.yml` | GitHub Actions CI 工作流模板 |
| `run-checks.sh` | 本地一键运行脚本（Linux/macOS/WSL） |
| `Makefile` | Make 快捷命令（Linux/macOS/WSL） |

---

## 二、快速开始（3步）

### Step 1：安装依赖

```bash
pip install pyyaml jsonschema
```

### Step 2：准备你的配置文件

确保以下文件存在：
- `domain-config.yaml` — 你的领域配置（使用 `domain-config.template.yaml` 为起点）
- `references/strategy.yaml` — 策略定义（直接使用框架自带）
- `references/domain-config.schema.yaml` — 配置规范（直接使用框架自带）

### Step 3：运行检查

```bash
# 方式A：Shell 脚本
chmod +x references/ci-cd/run-checks.sh
./references/ci-cd/run-checks.sh domain-config.yaml

# 方式B：Make（如果安装了 make）
make -f references/ci-cd/Makefile validate
make -f references/ci-cd/Makefile check

# 方式C：直接调用 Python
python references/domain-config-validator.py domain-config.yaml --verbose
python references/checker.py domain-config.yaml ai-output.txt --detailed
```

---

## 三、GitHub Actions 接入步骤

1. 在你的仓库创建 `.github/workflows/` 目录
2. 将 `github-actions.yml` 复制进去
3. 修改文件中的 `env` 块，调整路径变量：

```yaml
env:
  CONFIG_FILE: "domain-config.yaml"       # 你的配置文件路径
  STRATEGY_FILE: "references/strategy.yaml"
  SCHEMA_FILE: "references/domain-config.schema.yaml"
  VALIDATOR_SCRIPT: "references/domain-config-validator.py"
  CHECKER_SCRIPT: "references/checker.py"
  OUTPUTS_DIR: "ai-outputs"               # AI 输出文件存放目录
  MIN_SCORE: 60                            # 最低合规评分（0-100）
```

4. 在仓库中创建 `ai-outputs/` 目录，将要检查的 AI 输出文本文件（.txt）放入
5. Push 代码，CI 自动运行

---

## 四、CI 包含三个 Job

```
Push/PR
  |
  v
[Job 1] validate-config          ← 检查 domain-config.yaml 格式
  |  success
  v
[Job 2] check-outputs            ← 检查 ai-outputs/ 中所有 .txt 文件
  |
  v (always)
[Job 3] generate-report          ← 生成完整报告 artifact（可下载）
```

- Job 1 失败 → Job 2 不会运行（不浪费 CI 时间）
- Job 3 无论 Job 2 成功/失败都运行（确保总有报告可下载）

---

## 五、评分阈值说明

`checker.py` 对每个输出文件打分（0-100分），判定分级：

| 分数 | 等级 | CI 行为 |
|------|------|---------|
| 90-100 | A（优秀） | 通过 |
| 75-89 | B（良好） | 通过 |
| 60-74 | C（及格） | 通过（默认阈值） |
| 0-59 | D（不合格） | CI 失败（拦截） |

修改 `MIN_SCORE` 可调整严格程度：
- `MIN_SCORE: 75` — 更严格，B 以上才通过
- `MIN_SCORE: 0` — 仅检测，不拦截（适合观察期）

---

## 六、常见问题

**Q：yaml 文件修改后 CI 才触发，我不想每次都等 CI**  
A：使用 `run-checks.sh` 或 `make` 在提交前本地验证。

**Q：CI 报 "No output files found"**  
A：检查 `OUTPUTS_DIR` 路径是否正确，目录是否包含 `.txt` 文件。

**Q：想排除某些文件不检查**  
A：在 `.github/workflows/github-actions.yml` 的 `paths` 部分添加排除规则，
或在 `run-checks.sh` 中跳过特定文件名。

**Q：想在本地 Windows 上运行**  
A：直接用 Python 命令调用，无需 shell 脚本：
```bat
python references\domain-config-validator.py domain-config.yaml --verbose
python references\checker.py domain-config.yaml ai-output.txt --detailed
```
