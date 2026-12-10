#!/usr/bin/env python3
"""实例仓自检：治理模板装进具体仓库后的最低一致性。

与 `validate_template.py` 的分工：
- `validate_template.py` 校验「模板本身」，要求 `hil.yml` 等模板专属文件，只在 repo-template 侧有意义；
- `validate_repo.py` 校验「实例仓」，只查本仓真实可用的文件与入口，不要求模板专属文件。

检查项：
1. 治理文件齐全（不含 hil.yml）。
2. pyproject.toml 可安装，dev 依赖含 pytest。
3. 契约测试入口存在（tests/contract 或 modules/*/tests/contract）。
4. 每个 modules/<域>/ 在 CODEOWNERS 里有对应规则。
5. 风险分类器对治理路径判 T4，空变更 fail-closed。
6. 合入门禁仍绑定当前提交的原生 Approve，不吃标签。
7. 模块元数据一致（本仓还没有 module.yaml 时由 validate_modules.py WARN 放行）。
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

REQUIRED = [
    ".github/CODEOWNERS",
    ".github/pull_request_template.md",
    ".github/workflows/ci.yml",
    ".github/workflows/ai-triage.yml",
    ".github/workflows/ai-review.yml",
    ".github/workflows/merge-after-human.yml",
    "policy/risk-tiers.yaml",
    "policy/changed.example.txt",
    "module-map.yaml",
    "docs/OWNERSHIP.md",
    "tools/risk_classify.py",
    "tools/validate_modules.py",
    "labels.yml",
    "pyproject.toml",
    "Makefile",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
]

PLACEHOLDER_OWNER = "REPLACE-WITH-GITHUB-HANDLE"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def check_pyproject() -> None:
    path = ROOT / "pyproject.toml"
    if not path.is_file():
        fail("缺少 pyproject.toml")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if "build-system" not in data:
        fail("pyproject.toml 缺少 [build-system]，CI 无法 pip install -e")
    project = data.get("project") or {}
    if not project.get("name"):
        fail("pyproject.toml 缺少 [project].name")
    dev = (project.get("optional-dependencies") or {}).get("dev") or []
    if not any(str(dep).lower().startswith("pytest") for dep in dev):
        fail("pyproject.toml 的 dev 依赖里没有 pytest")
    print("OK: pyproject.toml 可安装且含 pytest")


def check_contract_tests() -> None:
    candidates = [ROOT / "tests/contract"]
    candidates += sorted(ROOT.glob("modules/*/tests/contract"))
    for path in candidates:
        if path.is_dir() and any(path.rglob("test_*.py")):
            print(f"OK: 契约测试入口 {path.relative_to(ROOT).as_posix()}")
            return
    fail("找不到契约测试入口（tests/contract 或 modules/*/tests/contract 下没有 test_*.py）")


def codeowners_patterns() -> list[str]:
    path = ROOT / ".github/CODEOWNERS"
    if not path.is_file():
        fail("缺少 .github/CODEOWNERS")
    patterns: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts:
            patterns.append(parts[0])
    return patterns


def check_codeowners() -> None:
    patterns = codeowners_patterns()
    domains = sorted(
        p.name
        for p in (ROOT / "modules").glob("*")
        if p.is_dir() and p.name != "__pycache__"
    )
    if not domains:
        print("WARN: modules/ 下没有域目录")
        return
    missing = []
    for domain in domains:
        needle = f"/modules/{domain}/"
        if not any(p in (needle, needle.rstrip("/")) for p in patterns):
            missing.append(needle)
    if missing:
        fail("CODEOWNERS 缺少规则：" + "、".join(missing))
    print(f"OK: CODEOWNERS 覆盖 {len(domains)} 个模块域")


def check_owner_placeholders() -> None:
    hits: list[str] = []
    for rel in ["docs/OWNERSHIP.md", ".github/CODEOWNERS"]:
        path = ROOT / rel
        if path.is_file() and PLACEHOLDER_OWNER in path.read_text(encoding="utf-8"):
            hits.append(rel)
    for module_file in sorted(ROOT.glob("modules/*/*/module.yaml")):
        if PLACEHOLDER_OWNER in module_file.read_text(encoding="utf-8"):
            hits.append(module_file.relative_to(ROOT).as_posix())
    if hits:
        print("WARN: owner 仍是占位符 @REPLACE-WITH-GITHUB-HANDLE：" + "、".join(hits))
        print("WARN: 挂 GitHub 前必须替换为真实团队/账号，否则 CODEOWNERS 不生效")
    else:
        print("OK: owner 占位符已替换")


def run_classify(changed_text: str) -> tuple[int, dict]:
    with tempfile.TemporaryDirectory() as tmp:
        changed = Path(tmp) / "changed.txt"
        changed.write_text(changed_text, encoding="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/risk_classify.py"),
                "--files",
                str(changed),
                "--policy",
                str(ROOT / "policy/risk-tiers.yaml"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    data = json.loads(result.stdout) if result.stdout.strip() else {}
    return result.returncode, data


def check_classifier() -> None:
    code, data = run_classify(".github/workflows/ci.yml\n")
    if code != 0 or data.get("tier") != "T4":
        fail(f"治理路径没有被判为 T4：code={code}, data={data}")
    code, data = run_classify("\n# 只有注释\n")
    if code != 2 or not data.get("fail_closed"):
        fail(f"空变更没有 fail-closed：code={code}, data={data}")
    print("OK: 治理路径强制 T4；空变更 fail-closed")


def check_merge_gate() -> None:
    merge_yml = (ROOT / ".github/workflows/merge-after-human.yml").read_text(encoding="utf-8")
    if "github.event.label.name == 'human-approved'" in merge_yml:
        fail("merge-after-human.yml 仍用 human-approved 标签触发合入")
    if "commit_id" not in merge_yml or "headRefOid" not in merge_yml:
        fail("merge-after-human.yml 没有校验「当前提交上的 Approve」")
    if "AUTOMERGE_ENABLED" not in merge_yml:
        fail("merge-after-human.yml 缺少 AUTOMERGE_ENABLED 默认关闭门禁")
    if "--match-head-commit" not in merge_yml:
        fail("merge-after-human.yml 的 gh pr merge 没有 --match-head-commit")
    if 'gh pr merge --disable-auto "$PR" || true' in merge_yml:
        fail("撤销 auto-merge 被 || true 吞错")
    for rel in [".github/workflows/ci.yml", ".github/workflows/ai-review.yml"]:
        if "merge_group" not in (ROOT / rel).read_text(encoding="utf-8"):
            fail(f"{rel} 缺少 merge_group 触发，merge queue 里的 required check 会永远 pending")
    print("OK: 合入绑定当前提交 Approve；自动合入默认关闭且绑定 SHA；merge_group 已覆盖")


def check_triage_order() -> None:
    text = (ROOT / ".github/workflows/ai-triage.yml").read_text(encoding="utf-8")
    clear = text.find("Clear stale risk labels")
    classify = text.find("risk_classify.py")
    if clear < 0:
        fail("ai-triage.yml 缺少清旧 risk:* 标签的步骤")
    if classify < 0:
        fail("ai-triage.yml 找不到 risk_classify.py 调用")
    if clear > classify:
        fail("ai-triage.yml 的清标签步骤必须在分类之前")
    if "previous_filename" not in text:
        fail("ai-triage.yml 没有把 previous_filename 传给分类器")
    clear_line = text.count("\n", 0, clear) + 1
    classify_line = text.count("\n", 0, classify) + 1
    print(f"OK: ai-triage 清标签先于分类（{clear_line} < {classify_line}）；重命名传旧路径")


def check_no_template_validator() -> None:
    stray = ROOT / "tools/validate_template.py"
    if stray.exists():
        fail("实例仓不应包含 tools/validate_template.py（模板侧专用，会要求 hil.yml）")
    print("OK: 实例仓未残留 validate_template.py")


def check_modules() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/validate_modules.py"),
            "--root",
            str(ROOT),
            "--map",
            "module-map.yaml",
            "--docs",
            "docs/OWNERSHIP.md",
            "--codeowners",
            ".github/CODEOWNERS",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    print(result.stdout.strip())
    if result.returncode != 0:
        if result.stderr.strip():
            print(result.stderr.strip())
        fail("模块元数据不一致")


def main() -> int:
    for rel in REQUIRED:
        if not (ROOT / rel).is_file():
            fail(f"缺少 {rel}")
    print(f"OK: {len(REQUIRED)} 个必需文件")

    for rel in [
        ".github/workflows/ci.yml",
        ".github/workflows/ai-triage.yml",
        ".github/workflows/ai-review.yml",
        ".github/workflows/merge-after-human.yml",
        "policy/risk-tiers.yaml",
        "labels.yml",
    ]:
        yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
    print("OK: workflow / policy / labels YAML 可解析")

    check_pyproject()
    check_contract_tests()
    check_codeowners()
    check_owner_placeholders()
    check_classifier()
    check_merge_gate()
    check_triage_order()
    check_no_template_validator()
    check_modules()
    print("PASS: instance repo is internally consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
