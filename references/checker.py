#!/usr/bin/env python3
"""
checker.py
输出合规检查器 - 检查 AI 输出是否符合 domain-config.yaml 中的规则

功能:
1. 读取 domain-config.yaml 的 validation 配置
2. 检查 AI 输出是否包含 required_phrases
3. 检查 AI 输出是否包含 forbidden_phrases
4. 检查来源标注、时效标注、免责声明
5. 输出合规评分和改进建议

使用方法:
    python checker.py <config-file> <output-file> [options]

示例:
    python checker.py domain-config.yaml ai-output.txt
    python checker.py my-config.yaml output.txt --detailed
"""

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

# 设置标准输出编码为 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

import yaml


# ========== 默认文件路径 ==========
DEFAULT_CONFIG = "domain-config.yaml"


def load_yaml(file_path: str) -> dict[str, Any]:
    """加载 YAML 文件"""
    path = Path(file_path)
    if not path.exists():
        print(f"[ERROR] 文件不存在: {file_path}")
        sys.exit(1)

    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except yaml.YAMLError as e:
        print(f"[ERROR] YAML 解析失败: {file_path}")
        print(f"        错误详情: {e}")
        sys.exit(1)


def load_text(file_path: str) -> str:
    """加载文本文件"""
    path = Path(file_path)
    if not path.exists():
        print(f"[ERROR] 文件不存在: {file_path}")
        sys.exit(1)

    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        print(f"[ERROR] 文件读取失败: {file_path}")
        print(f"        错误详情: {e}")
        sys.exit(1)


def check_forbidden_phrases(text: str, forbidden_phrases: list[str]) -> tuple[bool, list[str]]:
    """
    检查文本中是否包含禁止出现的表述
    返回: (是否通过, 违规列表)
    """
    if not forbidden_phrases:
        return True, []

    violations = []
    for phrase in forbidden_phrases:
        # 使用正则表达式进行模糊匹配（忽略大小写）
        pattern = re.compile(re.escape(phrase), re.IGNORECASE)
        if pattern.search(text):
            violations.append(phrase)

    return len(violations) == 0, violations


def check_required_phrases(text: str, required_phrases: list[str]) -> tuple[bool, list[str]]:
    """
    检查文本中是否包含必须出现的表述
    返回: (是否通过, 缺失列表)
    """
    if not required_phrases:
        return True, []

    missing = []
    for phrase in required_phrases:
        pattern = re.compile(re.escape(phrase), re.IGNORECASE)
        if not pattern.search(text):
            missing.append(phrase)

    return len(missing) == 0, missing


def check_source_label(text: str, min_sources: int = 1) -> tuple[bool, str]:
    """
    检查输出中是否标注了来源，并统计来源数量
    返回: (是否通过, 说明)
    """
    # 常见来源标注模式
    source_patterns = [
        r"来源[：:]",
        r"参考[：:]",
        r"根据.*?[法规|法律|规定|公告]",
        r"\[.*?\]",  # 方括号引用
        r"《.*?》",  # 书名号
    ]

    has_source = False
    for pattern in source_patterns:
        if re.search(pattern, text):
            has_source = True
            break

    if not has_source:
        return False, "未检测到来源标注（建议添加 来源： 或引用标记）"

    # 统计来源数量
    source_count = 0
    count_patterns = [
        r"来源[：:]\s*\S",
        r"参考[：:]\s*\S",
        r"\[P\d\]",
        r"《[^》]+》",
    ]
    for pattern in count_patterns:
        source_count += len(re.findall(pattern, text))

    if source_count >= min_sources:
        return True, f"检测到来源标注（约 {source_count} 处，要求 >= {min_sources}）"
    else:
        return False, f"来源数量不足（检测到约 {source_count} 处，要求 >= {min_sources}）"


def check_timeliness(text: str) -> tuple[bool, str]:
    """
    检查输出中是否包含时效标注
    返回: (是否通过, 说明)
    """
    # 时效标注模式
    time_patterns = [
        r"截至.*?有效",
        r"于.*?失效",
        r"以.*?为准",
        r"请注意.*?时效",
        r"如有.*?更新",
        r"\d{4}年\d{1,2}月\d{1,2}日",
    ]

    for pattern in time_patterns:
        if re.search(pattern, text):
            return True, "检测到时效标注"

    return False, "未检测到时效标注（建议添加时效说明）"


def check_disclaimer(text: str) -> tuple[bool, str]:
    """
    检查输出中是否包含免责声明
    返回: (是否通过, 说明)
    """
    # 免责声明模式
    disclaimer_patterns = [
        r"仅供参考",
        r"不构成.*?建议",
        r"请以.*?为准",
        r"建议.*?核实",
        r"不承担.*?责任",
    ]

    for pattern in disclaimer_patterns:
        if re.search(pattern, text):
            return True, "检测到免责声明"

    return False, "未检测到免责声明（建议添加 仅供参考 等表述）"


def check_dimension_mismatch(text: str, mismatch_warning_phrases: list[str]) -> tuple[bool, str]:
    """
    检查输出中是否包含「维度不一致警告语句」而没有对应的边界说明
    
    逻辑：
    - 若文本含有 "也适用于/同样适用/参照执行/可以类推" 等跨维度合并语句，
      且没有配套的 "适用边界/不适用情形/主体/年度" 等边界说明，
      则判定为可能存在 RL-MISMATCH 风险。
    - 若文本已包含边界声明（适用边界/主体/时间/场景），则视为已处理。
    返回: (是否通过, 说明)
    """
    if not mismatch_warning_phrases:
        # 默认检查关键词
        mismatch_warning_phrases = ["也适用于", "同样适用", "参照执行", "可以类推"]

    # 检测触发词
    triggered = []
    for phrase in mismatch_warning_phrases:
        pattern = re.compile(re.escape(phrase), re.IGNORECASE)
        if pattern.search(text):
            triggered.append(phrase)

    if not triggered:
        return True, "未检测到潜在边界错配风险词"

    # 若有触发词，检查是否有配套的边界说明
    boundary_patterns = [
        r"适用边界",
        r"不适用情形",
        r"适用于.*?主体",
        r"仅适用于",
        r"主体[:：]",
        r"年度[:：]",
        r"场景[:：]",
    ]
    has_boundary_note = any(
        re.search(bp, text) for bp in boundary_patterns
    )

    if has_boundary_note:
        return True, f"检测到跨维度表述（{triggered}），但已有适用边界说明"
    else:
        return False, (
            f"检测到跨维度合并表述（{triggered}），"
            "但未找到配套的适用边界说明，可能存在 RL-MISMATCH 风险"
        )


def calculate_score(results: dict[str, Any]) -> tuple[int, int]:
    """
    计算合规评分
    返回: (得分, 总分)
    """
    score = 0
    total = 0

    # 禁止表述检查 (20分)
    total += 20
    if results["forbidden_phrases"]["passed"]:
        score += 20

    # 必需要表述检查 (20分)
    total += 20
    if results["required_phrases"]["passed"]:
        score += 20

    # 来源标注检查 (20分)
    total += 20
    if results["source_label"]["passed"]:
        score += 20

    # 时效标注检查 (15分)
    total += 15
    if results["timeliness"]["passed"]:
        score += 15

    # 免责声明检查 (15分)
    total += 15
    if results["disclaimer"]["passed"]:
        score += 15

    # 边界错配检查 (10分) — RL-MISMATCH
    total += 10
    if results["dimension_mismatch"]["passed"]:
        score += 10

    return score, total


def print_section(title: str):
    """打印分节标题"""
    print()
    print("=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_result(check_name: str, passed: bool, details: str = "", suggestion: str = ""):
    """打印单项检查结果"""
    status = "[PASS]" if passed else "[FAIL]"
    print(f"\n  {status}  {check_name}")
    if details:
        print(f"         {details}")
    if suggestion and not passed:
        print(f"         建议: {suggestion}")


def main():
    parser = argparse.ArgumentParser(
        description="输出合规检查器 - 检查 AI 输出是否符合 domain-config.yaml 中的规则",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python checker.py domain-config.yaml ai-output.txt
  python checker.py my-config.yaml output.txt --detailed
  python checker.py --config-only domain-config.yaml  # 仅显示配置，不检查文件
        """
    )
    parser.add_argument(
        "config",
        nargs="?",
        default=DEFAULT_CONFIG,
        help=f"配置文件路径 (默认: {DEFAULT_CONFIG})"
    )
    parser.add_argument(
        "output",
        nargs="?",
        help="AI 输出文件路径（如果不提供，仅显示配置）"
    )
    parser.add_argument(
        "--detailed", "-d",
        action="store_true",
        help="输出详细检查报告"
    )
    parser.add_argument(
        "--config-only",
        action="store_true",
        help="仅显示配置，不检查文件"
    )

    args = parser.parse_args()

    print_section("反AI幻觉协议 — 输出合规检查器")
    print(f"  配置文件: {args.config}")

    # 加载配置文件
    config = load_yaml(args.config)
    validation = config.get("validation", {})

    # 显示配置
    print()
    print("  [配置内容]")
    print(f"    检查来源标注: {validation.get('check_source_label', True)}")
    print(f"    检查时效标注: {validation.get('check_timeliness', True)}")
    print(f"    检查免责声明: {validation.get('check_disclaimer', True)}")
    print(f"    最少来源数: {validation.get('min_sources', 2)}")
    print(f"    禁止表述数量: {len(validation.get('forbidden_phrases', []))}")
    print(f"    必需表述数量: {len(validation.get('required_phrases', []))}")

    if args.config_only or not args.output:
        print()
        print("  [提示] 提供输出文件路径以执行检查")
        return

    print(f"\n  输出文件: {args.output}")

    # 加载输出文件
    text = load_text(args.output)

    if args.detailed:
        print()
        print("  [输出内容预览]")
        preview = text[:500] + "..." if len(text) > 500 else text
        print(f"  {preview}")

    # ========== 执行检查 ==========
    print()
    print("  [检查结果]")

    results = {}

    # --- 检查1: 禁止表述 ---
    forbidden_phrases = validation.get("forbidden_phrases", [])
    passed, violations = check_forbidden_phrases(text, forbidden_phrases)
    results["forbidden_phrases"] = {
        "passed": passed,
        "violations": violations
    }
    print_result(
        "禁止表述检查",
        passed,
        details=f"违规表述: {violations}" if not passed else "未检测到禁止表述",
        suggestion="删除或替换禁止表述" if not passed else ""
    )

    # --- 检查2: 必需表述 ---
    required_phrases = validation.get("required_phrases", [])
    passed, missing = check_required_phrases(text, required_phrases)
    results["required_phrases"] = {
        "passed": passed,
        "missing": missing
    }
    print_result(
        "必需表述检查",
        passed,
        details=f"缺失表述: {missing}" if not passed else "包含所有必需表述",
        suggestion="添加缺失的必需表述" if not passed else ""
    )

    # --- 检查3: 来源标注 ---
    if validation.get("check_source_label", True):
        min_sources = validation.get("min_sources", 1)
        passed, details = check_source_label(text, min_sources)
        results["source_label"] = {
            "passed": passed,
            "details": details
        }
        print_result(
            "来源标注检查",
            passed,
            details=details,
            suggestion="添加来源标注，如 来源：XXX" if not passed else ""
        )
    else:
        results["source_label"] = {"passed": True, "details": "未启用检查"}
        print_result("来源标注检查", True, details="未启用检查")

    # --- 检查4: 时效标注 ---
    if validation.get("check_timeliness", True):
        passed, details = check_timeliness(text)
        results["timeliness"] = {
            "passed": passed,
            "details": details
        }
        print_result(
            "时效标注检查",
            passed,
            details=details,
            suggestion="添加时效标注，如 截至XXXX年有效 " if not passed else ""
        )
    else:
        results["timeliness"] = {"passed": True, "details": "未启用检查"}
        print_result("时效标注检查", True, details="未启用检查")

    # --- 检查5: 免责声明 ---
    if validation.get("check_disclaimer", True):
        passed, details = check_disclaimer(text)
        results["disclaimer"] = {
            "passed": passed,
            "details": details
        }
        print_result(
            "免责声明检查",
            passed,
            details=details,
            suggestion="添加免责声明，如 仅供参考 " if not passed else ""
        )
    else:
        results["disclaimer"] = {"passed": True, "details": "未启用检查"}
        print_result("免责声明检查", True, details="未启用检查")

    # --- 检查6: 边界错配 (RL-MISMATCH) ---
    if validation.get("check_dimension_match", True):
        mismatch_warning_phrases = validation.get("mismatch_warning_phrases", [])
        passed, details = check_dimension_mismatch(text, mismatch_warning_phrases)
        results["dimension_mismatch"] = {
            "passed": passed,
            "details": details
        }
        print_result(
            "边界错配检查 (RL-MISMATCH)",
            passed,
            details=details,
            suggestion="为跨维度表述添加适用边界说明，或拆分为分别标注的结论" if not passed else ""
        )
    else:
        results["dimension_mismatch"] = {"passed": True, "details": "未启用检查"}
        print_result("边界错配检查 (RL-MISMATCH)", True, details="未启用检查")

    # ========== 合规评分 ==========
    print()
    score, total = calculate_score(results)
    percentage = int(score / total * 100)

    print_section("合规评分")

    # 评分等级
    if percentage >= 90:
        grade = "A (优秀)"
        color = "绿色"
    elif percentage >= 70:
        grade = "B (良好)"
        color = "黄色"
    elif percentage >= 50:
        grade = "C (及格)"
        color = "橙色"
    else:
        grade = "D (不及格)"
        color = "红色"

    print(f"\n  得分: {score}/{total} ({percentage}%)")
    print(f"  等级: {grade}")

    # 改进建议
    if percentage < 90:
        print()
        print("  [改进建议]")
        if not results["forbidden_phrases"]["passed"]:
            print(f"    - 删除禁止表述: {', '.join(results['forbidden_phrases']['violations'])}")
        if not results["required_phrases"]["passed"]:
            print(f"    - 添加必需表述: {', '.join(results['required_phrases']['missing'])}")
        if not results["source_label"]["passed"]:
            print("    - 添加来源标注")
        if not results["timeliness"]["passed"]:
            print("    - 添加时效标注")
        if not results["disclaimer"]["passed"]:
            print("    - 添加免责声明")
        if not results["dimension_mismatch"]["passed"]:
            print("    - RL-MISMATCH: 为跨维度表述添加适用边界说明（主体/时间/场景/业务）")

    print()
    print("=" * 70)
    print()


if __name__ == "__main__":
    main()
