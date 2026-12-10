#!/usr/bin/env python3
"""自检 AI 开发治理模板。

检查：
1. 必需文件存在（含 pyproject.toml 和自带的风险分类样例）；
2. workflow / policy YAML 可解析；
3. 风险分类：治理文件强制 T4、混合 PR 取最高、重命名前后都判、未匹配不降为 T0、
   空变更/坏策略直接 fail-closed；
4. 所有 Tier 都要求人类确认；只有 T0/T1 允许 owner 确认后自动排队；
5. merge-after-human.yml 不再用 human-approved 标签做合入依据；
6. ci.yml 有 merge_group 触发；
7. validate_modules.py 在自带 fixture 上通过、在人为制造的不一致上失败。
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = [
    ".github/workflows/ci.yml",
    ".github/workflows/ai-triage.yml",
    ".github/workflows/ai-review.yml",
    ".github/workflows/merge-after-human.yml",
    ".github/workflows/hil.yml",
    ".github/CODEOWNERS",
    ".github/pull_request_template.md",
    "policy/risk-tiers.yaml",
    "policy/changed.example.txt",
    "tools/risk_classify.py",
    "tools/validate_modules.py",
    "tools/fixtures/modules-ok/module-map.yaml",
    "labels.yml",
    "pyproject.toml",
    "Makefile",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "docs/adr/ADR-0002-ai-review-and-merge.md",
]


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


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
        if not result.stdout.strip():
            fail(f"风险分类没有输出。stderr={result.stderr}")
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            fail(f"风险分类输出不是 JSON: {exc}")
    return result.returncode, data


def expect_tier(changed_text: str, tier: str) -> dict:
    code, data = run_classify(changed_text)
    if code != 0:
        fail(f"风险分类失败（{code}）：{changed_text!r} -> {data}")
    if data.get("tier") != tier:
        fail(f"期望 {tier}，实际 {data.get('tier')}；输入={changed_text!r}")
    return data


def main() -> int:
    for rel in REQUIRED:
        if not (ROOT / rel).is_file():
            fail(f"missing {rel}")
    print(f"OK: {len(REQUIRED)} required files")

    for rel in [
        ".github/workflows/ci.yml",
        ".github/workflows/ai-triage.yml",
        ".github/workflows/ai-review.yml",
        ".github/workflows/merge-after-human.yml",
        ".github/workflows/hil.yml",
        "policy/risk-tiers.yaml",
        "labels.yml",
    ]:
        yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
        print(f"OK: yaml {rel}")

    # 1) 自带样例：security/keys.yaml -> T4
    expect_tier((ROOT / "policy/changed.example.txt").read_text(encoding="utf-8"), "T4")
    print("OK: risk classifier -> T4")

    # 2) 治理文件强制 T4
    for path in [".github/workflows/ci.yml", "policy/risk-tiers.yaml", "tools/risk_classify.py"]:
        expect_tier(path + "\n", "T4")
    print("OK: governance paths forced to T4")

    # 3) 混合 PR：文档 + 治理文件 -> T4，且 T0 的检查不能丢
    mixed = expect_tier("docs/README.md\n.github/workflows/ci.yml\n", "T4")
    if "T0" not in mixed.get("tiers_hit", []):
        fail(f"混合 PR 丢了 T0 命中：{mixed.get('tiers_hit')}")
    if "lint" not in mixed.get("required_checks", []):
        fail("混合 PR 的 required_checks 没有取并集")
    print("OK: mixed PR -> T4 with union checks")

    # 4) 重命名：旧路径在 T4、新路径在 T0 -> 取 T4
    renamed = expect_tier(".github/workflows/x.yml -> docs/x.md\n", "T4")
    if not renamed.get("governance_touched"):
        fail("重命名的旧路径没有被判为治理文件")
    print("OK: rename classifies previous path too")

    # 5) 未匹配文件不得降为 T0
    unmatched = expect_tier("weird/thing.xyz\n", "T2")
    if unmatched.get("unmatched") != ["weird/thing.xyz"]:
        fail(f"未匹配文件没有被标出：{unmatched.get('unmatched')}")
    print("OK: unmatched paths default to T2 and are listed")

    # 6) fail-closed：空变更
    code, empty = run_classify("\n# 只有注释\n")
    if code != 2 or not empty.get("fail_closed"):
        fail(f"空变更没有 fail-closed：code={code}, data={empty}")
    print("OK: empty change list fails closed")

    # 7) 风险策略本身
    tiers = yaml.safe_load((ROOT / "policy/risk-tiers.yaml").read_text(encoding="utf-8"))["tiers"]
    for name in ["T0", "T1", "T2", "T3", "T4"]:
        if name not in tiers:
            fail(f"missing tier {name}")
        if int(tiers[name].get("human_approvals", 0)) < 1:
            fail(f"{name} must require at least 1 human approval")
    for name in ["T2", "T3", "T4"]:
        if tiers[name].get("auto_merge_after_human", False):
            fail(f"{name} must not auto-merge")
    print("OK: human approval required for all tiers; auto-merge only T0/T1")

    # 8) 合入依据不能是标签
    merge_yml = (ROOT / ".github/workflows/merge-after-human.yml").read_text(encoding="utf-8")
    if "github.event.label.name == 'human-approved'" in merge_yml:
        fail("merge-after-human.yml 仍然用 human-approved 标签触发合入")
    if "commit_id" not in merge_yml or "headRefOid" not in merge_yml:
        fail("merge-after-human.yml 没有校验「当前提交上的 Approve」")
    print("OK: merge gate binds to native approval on head SHA")

    # 9) merge queue 必须能跑起来
    ci_yml = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    if "merge_group" not in ci_yml:
        fail("ci.yml 缺少 merge_group 触发")
    ai_review_yml = (ROOT / ".github/workflows/ai-review.yml").read_text(encoding="utf-8")
    if "merge_group" not in ai_review_yml:
        fail("ai-review.yml 缺少 merge_group 透传，merge queue 会永远 pending")
    print("OK: merge_group covered by ci and ai-review")

    # 10) 模块一致性校验器：正例通过、反例失败
    fixture = ROOT / "tools/fixtures/modules-ok"
    ok = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/validate_modules.py"),
            "--root",
            str(fixture),
            "--map",
            str(fixture / "module-map.yaml"),
            "--docs",
            str(fixture / "docs/OWNERSHIP.md"),
            "--codeowners",
            str(fixture / ".github/CODEOWNERS"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if ok.returncode != 0:
        fail(f"validate_modules 在自带 fixture 上失败：{ok.stdout}{ok.stderr}")
    print("OK: validate_modules passes on bundled fixture")

    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "modules-bad"
        shutil.copytree(fixture, bad)
        (bad / "module-map.yaml").write_text(
            "modules:\n  perception:\n    paths: [\"modules/perception/*\"]\n  skills:\n    paths: [\"modules/skills/*\"]\n",
            encoding="utf-8",
        )
        module_yaml = bad / "modules/perception/topus/module.yaml"
        module_yaml.write_text(
            module_yaml.read_text(encoding="utf-8").replace(
                "owner: perception-team", "owner: nobody-team"
            ),
            encoding="utf-8",
        )
        bad_run = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/validate_modules.py"),
                "--root",
                str(bad),
                "--map",
                str(bad / "module-map.yaml"),
                "--docs",
                str(bad / "docs/OWNERSHIP.md"),
                "--codeowners",
                str(bad / ".github/CODEOWNERS"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if bad_run.returncode == 0:
            fail("validate_modules 没有对 owner 不一致报错")
    print("OK: validate_modules fails on inconsistent fixture")

    print("PASS: template is internally consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
