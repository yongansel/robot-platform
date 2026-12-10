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
- 没有命中任何规则的单一文件按 default_tier（默认 T2），列入 unmatched，不会降为 T0；
  加 --strict-unmatched 时退出码 2。
- 任何分类失败（空变更、策略缺字段/类型错误、未知 Tier、坏重命名、非 UTF-8 输入）退出码 2。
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
        elif line.endswith(" ->"):
            previous, file = normalize(line[:-3]), ""
        elif line.startswith("-> "):
            previous, file = "", normalize(line[3:])
        elif line == "->":
            previous, file = "", ""
        elif "\t" in line:
            old, new = line.split("\t", 1)
            previous, file = normalize(old), normalize(new)
        else:
            file = normalize(line)
        if previous is not None and not previous:
            raise ClassifyError(f"changed.txt 第 {line_no} 行缺少旧路径（格式：old -> new）")
        if not file:
            raise ClassifyError(f"changed.txt 第 {line_no} 行是空路径")
        changes.append({"file": file, "previous": previous})
    return changes


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ClassifyError(message)


def _require_str_list(spec: dict, tier: str, key: str, *, allow_empty: bool) -> None:
    value = spec.get(key)
    _require(isinstance(value, list), f"{tier}.{key} 必须是数组")
    if not allow_empty:
        _require(bool(value), f"{tier}.{key} 不能为空")
    _require(
        all(isinstance(item, str) and item for item in value),
        f"{tier}.{key} 必须是非空字符串数组",
    )


def load_policy(path: Path) -> dict:
    policy = yaml.safe_load(path.read_text(encoding="utf-8"))
    _require(isinstance(policy, dict), "risk-tiers.yaml 不是 mapping")

    tiers = policy.get("tiers")
    _require(isinstance(tiers, dict) and bool(tiers), "risk-tiers.yaml 缺少 tiers")
    for name, spec in tiers.items():
        _require(name in ORDER, f"未知 Tier: {name}")
        _require(isinstance(spec, dict), f"{name} 必须是 mapping")
        _require_str_list(spec, name, "paths", allow_empty=True)
        _require_str_list(spec, name, "required_checks", allow_empty=False)
        for key in ("human_approvals", "ai_reviewers"):
            value = spec.get(key)
            _require(
                isinstance(value, int) and not isinstance(value, bool) and value >= 1,
                f"{name}.{key} 必须是 >=1 的整数",
            )
        _require(
            isinstance(spec.get("auto_merge_after_human"), bool),
            f"{name}.auto_merge_after_human 必须是布尔值",
        )
        if "canary" in spec:
            _require(isinstance(spec["canary"], bool), f"{name}.canary 必须是布尔值")

    governance = policy.get("governance")
    _require(isinstance(governance, dict), "risk-tiers.yaml 缺少 governance")
    _require(governance.get("tier") in ORDER, "governance.tier 非法")
    _require_str_list(governance, "governance", "paths", allow_empty=False)

    default_tier = policy.get("default_tier", "T2")
    _require(default_tier in ORDER, f"default_tier 非法: {default_tier!r}")
    _require(
        isinstance(policy.get("ai_review_required", True), bool),
        "ai_review_required 必须是布尔值",
    )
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
    parser.add_argument(
        "--strict-unmatched",
        action="store_true",
        help="存在未匹配路径时 fail-closed（exit 2）；默认按 T2 处理并列入 unmatched",
    )
    args = parser.parse_args()

    try:
        raw = Path(args.files).read_text(encoding="utf-8")
        changes = parse_changes(raw)
        policy = load_policy(Path(args.policy))
        result = classify(changes, policy)
    except (ClassifyError, OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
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

    if args.strict_unmatched and result["unmatched"]:
        result["fail_closed"] = True
        result["errors"] = [
            "存在未匹配路径且启用了 --strict-unmatched：" + ", ".join(result["unmatched"])
        ]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("FAIL-CLOSED: 未匹配路径（--strict-unmatched）", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
