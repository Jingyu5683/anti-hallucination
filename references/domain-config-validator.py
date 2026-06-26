#!/usr/bin/env python3
"""
domain-config-validator.py
验证 domain-config.yaml 的配置是否合法

功能:
1. 使用 JSON Schema 验证配置格式
2. 检查策略ID是否存在于 strategy.yaml 中
3. 检查策略风险匹配（高风险领域不能用太宽松策略）
4. 输出详细的验证报告

使用方法:
    python domain-config-validator.py [config-file] [options]

示例:
    python domain-config-validator.py domain-config.yaml
    python domain-config-validator.py my-config.yaml --strategy strategy.yaml --schema domain-config.schema.yaml
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

# 设置标准输出编码为 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

import yaml
try:
    import jsonschema
    from jsonschema import ValidationError
except ImportError:
    print("[ERROR] Missing jsonschema library. Install: pip install jsonschema")
    sys.exit(1)


# ========== 默认文件路径 ==========
DEFAULT_CONFIG = "domain-config.yaml"
DEFAULT_SCHEMA = "domain-config.schema.yaml"
DEFAULT_STRATEGY = "strategy.yaml"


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


def load_schema(file_path: str) -> dict[str, Any]:
    """加载 JSON Schema 文件"""
    path = Path(file_path)
    if not path.exists():
        print(f"[WARN ] Schema 文件不存在: {file_path}")
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"[WARN ] Schema 加载失败: {file_path}")
        print(f"        错误详情: {e}")
        return None


def validate_schema(config: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """
    使用 JSON Schema 验证配置格式
    返回错误列表（空列表表示验证通过）
    """
    if schema is None:
        return ["Schema 文件未加载，跳过格式验证"]

    errors = []
    try:
        jsonschema.validate(instance=config, schema=schema)
    except ValidationError as e:
        errors.append(f"Schema 验证失败: {e.message}")
        errors.append(f"  路径: {list(e.path)}")

    return errors


def extract_valid_strategy_ids(strategy_data: dict[str, Any]) -> dict[str, list[str]]:
    """
    从 strategy.yaml 中提取所有合法的策略ID
    返回格式: {"RL-TIME": ["S-TIME-1", "S-TIME-2", ...], ...}
    """
    valid_ids = {}

    strategies = strategy_data.get("strategies", {})
    for red_line, data in strategies.items():
        ids = []
        for strategy in data.get("strategies", []):
            ids.append(strategy["id"])
        valid_ids[red_line] = ids

    return valid_ids


def get_risk_level_recommendation(strategy_data: dict[str, Any]) -> dict[str, dict[str, str]]:
    """
    从 strategy.yaml 中提取每个策略的推荐风险等级
    返回格式: {"RL-TIME": {"S-TIME-1": "high", ...}, ...}
    """
    recommendations = {}

    strategies = strategy_data.get("strategies", {})
    for red_line, data in strategies.items():
        rec = {}
        for strategy in data.get("strategies", []):
            rec[strategy["id"]] = strategy.get("recommended_risk", "medium")
        recommendations[red_line] = rec

    return recommendations


def validate_strategy_ids(config: dict[str, Any], valid_ids: dict[str, list[str]]) -> list[str]:
    """
    验证 red_line_strategies 中的ID是否合法
    返回错误列表
    """
    errors = []

    red_line_strategies = config.get("red_line_strategies", {})
    for red_line, strategy_id in red_line_strategies.items():
        if red_line not in valid_ids:
            errors.append(f"未知的红线ID: {red_line}")
            continue

        if strategy_id not in valid_ids[red_line]:
            errors.append(f"策略ID不存在: {red_line}={strategy_id}")
            errors.append(f"  可选值: {valid_ids[red_line]}")

    return errors


def validate_risk_compatibility(
    config: dict[str, Any],
    strategy_data: dict[str, Any]
) -> list[str]:
    """
    验证策略与风险等级的兼容性
    高风险领域不能使用太宽松的策略
    返回错误列表
    """
    errors = []

    risk_level = config.get("risk_level", "medium")
    red_line_strategies = config.get("red_line_strategies", {})

    # 定义不兼容的组合：高风险 + 宽松策略
    # S-EXT-3 是"标注来源+不推断"（最宽松），S-EXT-2 是"拒绝跨界推断"（严格）
    incompatible = {
        "high": ["S-TIME-3", "S-SINGLE-3", "S-FAB-3", "S-EXT-3", "S-MIS-3"],
    }

    if risk_level not in incompatible:
        return errors

    forbidden = incompatible[risk_level]
    for red_line, strategy_id in red_line_strategies.items():
        if strategy_id in forbidden:
            errors.append(f"风险不兼容: risk_level={risk_level}, 但使用了宽松策略 {strategy_id}")
            errors.append(f"  建议: 高风险领域应使用更严格的策略")

    return errors


def validate_sources(config: dict[str, Any]) -> list[str]:
    """
    验证来源配置的合理性
    返回错误列表
    """
    errors = []

    risk_level = config.get("risk_level", "medium")
    sources = config.get("sources", {})

    # 高风险领域必须有 P0 来源
    if risk_level == "high":
        p0_sources = sources.get("P0", [])
        if not p0_sources or all(s.strip() == "" for s in p0_sources):
            errors.append(f"风险不兼容: risk_level=high, 但 sources.P0 为空")
            errors.append(f"  建议: 高风险领域必须配置一手权威来源")

    return errors


def validate_output_template(config: dict[str, Any]) -> list[str]:
    """
    验证输出模板配置
    返回错误列表
    """
    errors = []

    output = config.get("output", {})
    template = output.get("template", "")

    # 检查 template 是否非空
    if not template or template.strip() == "":
        errors.append(f"输出模板未配置: output.template 为空")
        errors.append(f"  建议: 填写模板组合，如 '模板1+强制免责'")

    return errors


def print_section(title: str):
    """打印分节标题"""
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_result(check_name: str, passed: bool, details: str = ""):
    """打印单项检查结果"""
    status = "[PASS]" if passed else "[FAIL]"
    print(f"  {status}  {check_name}")
    if details and not passed:
        for line in details.split("\n"):
            print(f"         {line}")


def main():
    parser = argparse.ArgumentParser(
        description="验证 domain-config.yaml 的配置是否合法",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python domain-config-validator.py domain-config.yaml
  python domain-config-validator.py my-config.yaml --strategy strategy.yaml
  python domain-config-validator.py --schema domain-config.schema.yaml
        """
    )
    parser.add_argument(
        "config",
        nargs="?",
        default=DEFAULT_CONFIG,
        help=f"配置文件路径 (默认: {DEFAULT_CONFIG})"
    )
    parser.add_argument(
        "--schema",
        default=DEFAULT_SCHEMA,
        help=f"JSON Schema 文件路径 (默认: {DEFAULT_SCHEMA})"
    )
    parser.add_argument(
        "--strategy",
        default=DEFAULT_STRATEGY,
        help=f"策略配置文件路径 (默认: {DEFAULT_STRATEGY})"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="输出详细日志"
    )

    args = parser.parse_args()

    print_section("反AI幻觉协议 — 配置验证器")
    print(f"  配置文件: {args.config}")
    print(f"  Schema:   {args.schema}")
    print(f"  策略文件: {args.strategy}")

    # 加载文件
    print()
    print("[1/4] 加载配置文件...")
    config = load_yaml(args.config)

    print("[2/4] 加载 Schema...")
    schema = load_schema(args.schema)

    print("[3/4] 加载策略配置...")
    strategy_data = load_yaml(args.strategy)

    # 开始验证
    print("[4/4] 执行验证...")
    print()

    all_errors = []
    all_warnings = []

    # --- 检查1: Schema 格式验证 ---
    print_section("检查1: Schema 格式验证")
    schema_errors = validate_schema(config, schema)
    passed = len(schema_errors) == 0
    print_result("Schema 格式验证", passed)
    if not passed:
        all_errors.extend(schema_errors)
        for err in schema_errors:
            print(f"         {err}")
    else:
        print("         配置格式符合 Schema 定义")

    # --- 检查2: 策略ID有效性 ---
    print_section("检查2: 策略ID有效性")
    valid_ids = extract_valid_strategy_ids(strategy_data)
    if args.verbose:
        print("         合法策略ID:")
        for red_line, ids in valid_ids.items():
            print(f"           {red_line}: {ids}")

    id_errors = validate_strategy_ids(config, valid_ids)
    passed = len(id_errors) == 0
    print_result("策略ID有效性", passed)
    if not passed:
        all_errors.extend(id_errors)
        for err in id_errors:
            print(f"         {err}")

    # --- 检查3: 风险兼容性 ---
    print_section("检查3: 风险兼容性")
    risk_errors = validate_risk_compatibility(config, strategy_data)
    passed = len(risk_errors) == 0
    print_result("风险兼容性", passed)
    if not passed:
        all_errors.extend(risk_errors)
        for err in risk_errors:
            print(f"         {err}")

    # --- 检查4: 来源配置 ---
    print_section("检查4: 来源配置")
    source_errors = validate_sources(config)
    passed = len(source_errors) == 0
    print_result("来源配置", passed)
    if not passed:
        all_errors.extend(source_errors)
        for err in source_errors:
            print(f"         {err}")

    # --- 检查5: 输出模板 ---
    print_section("检查5: 输出模板")
    template_errors = validate_output_template(config)
    passed = len(template_errors) == 0
    print_result("输出模板配置", passed)
    if not passed:
        all_errors.extend(template_errors)
        for err in template_errors:
            print(f"         {err}")

    # ========== 验证总结 ==========
    print_section("验证总结")

    if len(all_errors) == 0:
        print()
        print("  [PASS] 所有检查通过！配置文件合法。")
        print()
        sys.exit(0)
    else:
        print()
        print(f"  [FAIL] 发现 {len(all_errors)} 个错误：")
        print()
        for i, err in enumerate(all_errors, 1):
            print(f"     {i}. {err}")
        print()
        sys.exit(1)


if __name__ == "__main__":
    main()
