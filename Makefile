.PHONY: validate validate-template validate-modules classify labels-dry labels-apply

PY ?= python

# 实例仓自检：只查本仓真实存在的治理文件、测试入口与合入门禁。
validate:
	$(PY) tools/validate_repo.py

# 模板自检：只在 repo-template 侧有意义（要求 hil.yml 等模板专属文件）。
validate-template:
	$(PY) tools/validate_template.py

# 模块元数据一致性：module.yaml / module-map.yaml / OWNERSHIP.md / CODEOWNERS。
# 本仓还没有 module.yaml 时，校验器会 WARN 放行。
validate-modules:
	$(PY) tools/validate_modules.py --root . \
		--map module-map.yaml \
		--docs docs/OWNERSHIP.md \
		--codeowners .github/CODEOWNERS

classify:
	$(PY) tools/risk_classify.py --files policy/changed.example.txt --policy policy/risk-tiers.yaml

labels-dry:
	bash tools/setup_labels.sh

labels-apply:
	bash tools/setup_labels.sh --apply
