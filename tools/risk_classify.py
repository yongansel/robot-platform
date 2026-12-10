#!/usr/bin/env python3
"""根据变更文件与 policy/risk-tiers.yaml 判定 PR 风险等级。

用法：
    python tools/risk_classify.py --files changed.txt --policy policy/risk-tiers.yaml
    python tools/risk_classify.py --files changed.txt --policy policy/risk-tiers.yaml --json

changed.txt 每行一个变更文件，支持重命名：
    old/path.py -> new/path.py
    old/path.py\tnew/path.py

规则（fail-closed）：
- 逐文件判级；整个 PR 取所有文件里的最高 Tier。
- 重命名同时判旧路径和新路径，取更高者。
- governance 段里的路径（.github/、policy/、分类脚本自身）强制 T4。
- 多 Tier 命中时 required_checks 取并集、human_approvals/ai_reviewers 取最大值。
- 没有命中任何规则的单一文件按 default_tier（默认 T2），列入 unmatched，不会降为 T0。
- 任何分类失败（空变更、策略缺段、未知 Tier、格式错误）退出码 2，调用方必须停止合入。
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import sys
from pathlib import Path

import yaml

ORDER = ["T0", "T1", "T2", "T3", "T4"]


class ClassifyError(Exception):
    """分类失败：调用方必须把它当作「禁止合入」，不能当默认低风险。"""


def normalize(path: str) -> str:
    path = path.strip().replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def parse_changes(raw: str) -> list[dict]:
    """解析 changed.txt，返回 [{'file': 新路径, 'previous': 旧路径或 None}]。"""
    changes: list[dict] = []
    for line_no, raw_line in enumerate(raw.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        previous: str | None = None
        if " -> " in line:
            old, new = line.split(" -> ", 1)
            previous, file = normalize(old), normalize(new)
        elif "\t" in line:
            old, new = line.split("\t", 1)
            previous, file = normalize(old), normalize(new)
        else:
            file = normalize(line)
        if not file:
            raise ClassifyError(f"changed.txt 第 {line_no} 行是空路径")
        changes.append({"file": file, "previous": previous})
    return changes


def load_policy(path: Path) -> dict:
    policy = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(policy, dict):
        raise ClassifyError("risk-tiers.yaml 不是 mapping")
    tiers = policy.get("tiers")
    if not isinstance(tiers, dict) or not tiers:
        raise ClassifyError("risk-tiers.yaml 缺少 tiers")
    for name in tiers:
        if name not in ORDER:
            raise ClassifyError(f"未知 Tier: {name}")
    governance = policy.get("governance")
    if not isinstance(governance, dict) or not governance.get("paths"):
        raise ClassifyError("risk-tiers.yaml 缺少 governance.paths（防自我提权段）")
    return policy


def _match(path: str, patterns: list[str]) -> list[str]:
    return [p for p in patterns if fnmatch.fnmatch(path, p)]


def classify_path(path: str, policy: dict) -> tuple[str, list[str], str]:
    """返回 (tier, 命中的 pattern, 来源)。"""
    governance = policy["governance"]
    hits = _match(path, list(governance.get("paths", [])))
    if hits:
        return str(governance.get("tier", "T4")), hits, "governance"

    tiers = policy["tiers"]
    matched: list[tuple[str, str]] = []
    for tier, spec in tiers.items():
        for pattern in spec.get("paths", []):
            if fnmatch.fnmatch(path, pattern):
                matched.append((tier, pattern))
    if not matched:
        return str(policy.get("default_tier", "T2")), [], "default"

    best = max((tier for tier, _ in matched), key=ORDER.index)
    return best, [p for tier, p in matched if tier == best], "policy"


def classify(changes: list[dict], policy: dict) -> dict:
    if not changes:
        raise ClassifyError("变更文件列表为空，无法判级（fail-closed）")

    tiers = policy["tiers"]
    per_file: list[dict] = []
    for change in changes:
        file = change["file"]
        tier, patterns, source = classify_path(file, policy)
        entry = {
            "file": file,
            "previous_path": change.get("previous"),
            "tier": tier,
            "patterns": patterns,
            "source": source,
        }
        # 重命名：旧路径单独判级，取更高者。
        if change.get("previous"):
            prev_tier, prev_patterns, prev_source = classify_path(change["previous"], policy)
            if ORDER.index(prev_tier) > ORDER.index(tier):
                entry.update(
                    tier=prev_tier,
                    patterns=prev_patterns,
                    source=prev_source,
                    upgraded_by_previous_path=True,
                )
            entry["previous_tier"] = prev_tier
        per_file.append(entry)

    tiers_hit = sorted({e["tier"] for e in per_file}, key=ORDER.index)
    overall = tiers_hit[-1]

    required_checks: list[str] = []
    for tier in tiers_hit:
        for check in tiers.get(tier, {}).get("required_checks", []):
            if check not in required_checks:
                required_checks.append(check)

    human_approvals = max(int(tiers.get(t, {}).get("human_approvals", 0)) for t in tiers_hit)
    ai_reviewers = max(int(tiers.get(t, {}).get("ai_reviewers", 1)) for t in tiers_hit)
    auto_merge = overall in {"T0", "T1"} and all(
        bool(tiers.get(t, {}).get("auto_merge_after_human", False)) for t in tiers_hit
    )
    unmatched = [e["file"] for e in per_file if e["source"] == "default"]

    return {
        "tier": overall,
        "tiers_hit": tiers_hit,
        "description": tiers.get(overall, {}).get("description", ""),
        "files": [e["file"] for e in per_file],
        "per_file": per_file,
        "unmatched": unmatched,
        "governance_touched": any(e["source"] == "governance" for e in per_file),
        "required_checks": required_checks,
        "human_approvals": human_approvals,
        "ai_reviewers": ai_reviewers,
        "ai_review_required": bool(policy.get("ai_review_required", True)),
        "auto_merge_after_human": auto_merge,
        "canary": any(bool(tiers.get(t, {}).get("canary", False)) for t in tiers_hit),
        "fail_closed": False,
        "errors": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--files", required=True, help="每行一个变更文件；重命名用 ' -> ' 或 TAB 分隔")
    parser.add_argument("--policy", required=True, help="risk-tiers.yaml")
    parser.add_argument("--json", action="store_true", help="输出 JSON（默认也是 JSON）")
    args = parser.parse_args()

    try:
        raw = Path(args.files).read_text(encoding="utf-8")
        changes = parse_changes(raw)
        policy = load_policy(Path(args.policy))
        result = classify(changes, policy)
    except (ClassifyError, OSError, yaml.YAMLError) as exc:
        payload = {
            "tier": None,
            "fail_closed": True,
            "errors": [f"{type(exc).__name__}: {exc}"],
            "auto_merge_after_human": False,
            "required_checks": [],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
