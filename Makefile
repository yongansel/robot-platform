.PHONY: validate validate-modules classify labels-dry labels-apply

PY ?= python

# 实例仓自检：只查本仓真实存在的治理文件、测试入口与合入门禁。
validate:
	$(PY) tools/validate_repo.py

# 模块元数据一致性：module.yaml / module-map.yaml / OWNERSHIP.md / CODEOWNERS。
# fail-closed：模块目录缺 module.yaml 或元数据不一致都会失败。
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
