#!/usr/bin/env bash
# =====================================================================
# run-checks.sh — 本地快速运行所有合规检查
# =====================================================================
#
# 使用方法:
#   chmod +x run-checks.sh
#   ./run-checks.sh                        # 使用默认路径
#   ./run-checks.sh my-config.yaml         # 指定配置文件
#   ./run-checks.sh my-config.yaml output1.txt output2.txt  # 指定输出文件
#
# 依赖: python3, pyyaml, jsonschema
#   pip install pyyaml jsonschema
# =====================================================================

set -e

# ---- 默认路径（按需修改）----
CONFIG="${1:-domain-config.yaml}"
STRATEGY="${STRATEGY:-references/strategy.yaml}"
SCHEMA="${SCHEMA:-references/domain-config.schema.yaml}"
VALIDATOR="${VALIDATOR:-references/domain-config-validator.py}"
CHECKER="${CHECKER:-references/checker.py}"
OUTPUTS_DIR="${OUTPUTS_DIR:-ai-outputs}"
MIN_SCORE="${MIN_SCORE:-60}"

# ---- 颜色输出 ----
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'  # No Color

echo "=============================================="
echo "  Anti-Hallucination Compliance Check"
echo "  Config: $CONFIG"
echo "=============================================="
echo ""

# ---- Step 1: 验证配置文件 ----
echo "Step 1: Validating domain-config.yaml..."
echo "----------------------------------------------"
if python "$VALIDATOR" "$CONFIG" \
    --strategy "$STRATEGY" \
    --schema "$SCHEMA" \
    --verbose; then
    echo -e "${GREEN}[PASS] Config validation passed${NC}"
else
    echo -e "${RED}[FAIL] Config validation failed — stopping${NC}"
    exit 1
fi

echo ""

# ---- Step 2: 检查 AI 输出文件 ----
echo "Step 2: Checking AI output compliance..."
echo "----------------------------------------------"

# 收集要检查的输出文件
if [ "$#" -ge 2 ]; then
    # 命令行指定的文件
    OUTPUT_FILES=("${@:2}")
elif [ -d "$OUTPUTS_DIR" ]; then
    # 目录下所有 .txt 文件
    OUTPUT_FILES=("$OUTPUTS_DIR"/*.txt)
else
    echo -e "${YELLOW}[WARN] No output files found. Skipping compliance check.${NC}"
    echo "       Create '$OUTPUTS_DIR/' directory and put .txt files there,"
    echo "       or specify output files as arguments: ./run-checks.sh config.yaml output1.txt"
    exit 0
fi

FAILED=0
TOTAL=0

for output_file in "${OUTPUT_FILES[@]}"; do
    if [ -f "$output_file" ]; then
        TOTAL=$((TOTAL + 1))
        echo ""
        echo "  Checking: $output_file"
        if python "$CHECKER" "$CONFIG" "$output_file" --min-score "$MIN_SCORE"; then
            echo -e "  ${GREEN}[PASS]${NC} $output_file"
        else
            echo -e "  ${RED}[FAIL]${NC} $output_file"
            FAILED=$((FAILED + 1))
        fi
    fi
done

echo ""
echo "=============================================="
if [ $FAILED -eq 0 ]; then
    echo -e "  ${GREEN}All $TOTAL files passed!${NC}"
else
    echo -e "  ${RED}$FAILED / $TOTAL files failed.${NC}"
fi
echo "=============================================="

[ $FAILED -eq 0 ]
