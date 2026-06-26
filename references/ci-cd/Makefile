# =====================================================================
# Makefile — 反幻觉协议本地运行快捷方式
# =====================================================================
# 使用方法:
#   make validate              # 验证配置文件
#   make check                 # 检查所有输出文件
#   make check-file F=out.txt  # 检查单个输出文件
#   make all                   # 验证 + 检查
#   make install-deps          # 安装依赖
# =====================================================================

# ---- 路径配置（按需修改）----
CONFIG       ?= domain-config.yaml
STRATEGY     ?= references/strategy.yaml
SCHEMA       ?= references/domain-config.schema.yaml
VALIDATOR    ?= references/domain-config-validator.py
CHECKER      ?= references/checker.py
OUTPUTS_DIR  ?= ai-outputs
MIN_SCORE    ?= 60
PYTHON       ?= python3

.PHONY: all validate check check-file install-deps help

# 默认目标：验证 + 检查
all: validate check

# 安装依赖
install-deps:
	$(PYTHON) -m pip install pyyaml jsonschema

# 验证 domain-config.yaml 格式
validate:
	@echo "=============================================="
	@echo "  Validating $(CONFIG)"
	@echo "=============================================="
	$(PYTHON) $(VALIDATOR) $(CONFIG) \
		--strategy $(STRATEGY) \
		--schema $(SCHEMA) \
		--verbose

# 检查 ai-outputs/ 目录下所有输出文件
check:
	@echo "=============================================="
	@echo "  Checking outputs in $(OUTPUTS_DIR)/"
	@echo "=============================================="
	@FAILED=0; TOTAL=0; \
	for f in $(OUTPUTS_DIR)/*.txt; do \
		if [ -f "$$f" ]; then \
			TOTAL=$$((TOTAL+1)); \
			echo "  Checking: $$f"; \
			$(PYTHON) $(CHECKER) $(CONFIG) "$$f" --min-score $(MIN_SCORE) || FAILED=$$((FAILED+1)); \
		fi; \
	done; \
	echo ""; \
	echo "Result: $$FAILED / $$TOTAL files failed"; \
	[ $$FAILED -eq 0 ]

# 检查单个输出文件
# 用法: make check-file F=my-output.txt
check-file:
ifndef F
	$(error "Please specify a file: make check-file F=my-output.txt")
endif
	$(PYTHON) $(CHECKER) $(CONFIG) $(F) --detailed

# 显示帮助
help:
	@echo "Available targets:"
	@echo "  make all              - Validate config + check all outputs"
	@echo "  make validate         - Validate domain-config.yaml"
	@echo "  make check            - Check all .txt files in $(OUTPUTS_DIR)/"
	@echo "  make check-file F=X   - Check a single output file"
	@echo "  make install-deps     - Install Python dependencies"
	@echo ""
	@echo "Variables (override with make VAR=value):"
	@echo "  CONFIG=$(CONFIG)"
	@echo "  OUTPUTS_DIR=$(OUTPUTS_DIR)"
	@echo "  MIN_SCORE=$(MIN_SCORE)"
	@echo "  PYTHON=$(PYTHON)"
