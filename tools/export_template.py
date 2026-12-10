#!/usr/bin/env python3
"""把实例仓的安全门禁文件同步到模板目录（模板由脚本生成，禁止手改）。

唯一源头是 robot-platform（本仓）。MANIFEST 里的文件必须逐字一致，
不允许按仓适配：

  - .github/workflows/merge-after-human.yml
  - .github/workflows/ai-triage.yml
  - .github/workflows/ai-review.yml
  - tools/risk_classify.py
  - policy/risk-tiers.yaml

故意不在 MANIFEST 里（属于「按仓适配」文件，本脚本绝不覆盖）：

  - .github/workflows/ci.yml
  - .github/CODEOWNERS
  - Makefile
  - AGENTS.md
  - pyproject.toml

用法：
    # 只比对，不写；有差异 exit 1
    python tools/export_template.py --check --from . \
        --to ../robot-platform-architecture/ai-development/repo-template

    # 把 MANIFEST 文件写到模板
    python tools/export_template.py --from . \
        --to ../robot-platform-architecture/ai-development/repo-template
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

MANIFEST = [
    ".github/workflows/merge-after-human.yml",
    ".github/workflows/ai-triage.yml",
    ".github/workflows/ai-review.yml",
    "tools/risk_classify.py",
    "policy/risk-tiers.yaml",
]

PER_REPO = [
    ".github/workflows/ci.yml",
    ".github/CODEOWNERS",
    "Makefile",
    "AGENTS.md",
    "pyproject.toml",
]


def _validate_manifest() -> None:
    for rel in MANIFEST:
        path = Path(rel)
        if path.is_absolute() or ".." in path.parts:
            raise SystemExit(f"FAIL: MANIFEST 路径非法: {rel}")


def _compare(from_root: Path, to_root: Path) -> list[str]:
    problems: list[str] = []
    for rel in MANIFEST:
        src = from_root / rel
        dst = to_root / rel
        if not src.is_file():
            problems.append(f"{rel}: 源文件不存在")
        elif not dst.is_file():
            problems.append(f"{rel}: 模板缺少该文件")
        elif src.read_bytes() != dst.read_bytes():
            problems.append(f"{rel}: 内容不同")
    return problems


def _export(from_root: Path, to_root: Path) -> int:
    missing = [rel for rel in MANIFEST if not (from_root / rel).is_file()]
    if missing:
        for rel in missing:
            print(f"FAIL: 源文件不存在: {rel}", file=sys.stderr)
        return 2
    for rel in MANIFEST:
        dst = to_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes((from_root / rel).read_bytes())
        print(f"SYNC: {rel}")
    print(f"OK: {len(MANIFEST)} 个文件已同步到模板")
    return 0


def main() -> int:
    _validate_manifest()
    parser = argparse.ArgumentParser(
        description="把实例仓的安全门禁文件同步到模板（模板由脚本生成，禁止手改）。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "MANIFEST（逐字一致，不许按仓适配）：\n  - "
            + "\n  - ".join(MANIFEST)
            + "\n\n故意不在 MANIFEST（按仓适配，禁止被本脚本覆盖）：\n  - "
            + "\n  - ".join(PER_REPO)
        ),
    )
    parser.add_argument("--from", dest="from_root", default=".", help="实例仓根（默认当前目录）")
    parser.add_argument("--to", dest="to_root", required=True, help="模板目录（repo-template）")
    parser.add_argument("--check", action="store_true", help="只比对不写；有差异 exit 1")
    args = parser.parse_args()

    from_root = Path(args.from_root).resolve()
    to_root = Path(args.to_root).resolve()
    if not from_root.is_dir():
        print(f"FAIL: --from 不是目录: {from_root}", file=sys.stderr)
        return 2
    if not to_root.is_dir():
        print(f"FAIL: --to 不是目录: {to_root}", file=sys.stderr)
        return 2

    if args.check:
        problems = _compare(from_root, to_root)
        if problems:
            for problem in problems:
                print(f"DIFF: {problem}")
            print(f"FAIL: {len(problems)} 个文件与实例仓不一致")
            return 1
        print(f"OK: {len(MANIFEST)} 个文件与实例仓一致")
        return 0

    return _export(from_root, to_root)


if __name__ == "__main__":
    raise SystemExit(main())
