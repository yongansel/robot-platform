#!/usr/bin/env python3
"""校验「模块元数据 ↔ 权限 ↔ CI 路径」三方一致；不一致就 fail。

用法：
    python tools/validate_modules.py --root . \
        --map module-map.yaml \
        --docs docs/OWNERSHIP.md \
        --codeowners .github/CODEOWNERS

校验内容：
1. 每个 modules/<域>/<模块>/module.yaml 的 name 以 <域>. 开头。
2. 每个域在 module-map.yaml 里有条目（CI 路径过滤认得出它）。
3. 每个域在 docs/OWNERSHIP.md 里有行，且 owner 与 module.yaml 的 owner 一致。
4. 每个域在 .github/CODEOWNERS 里有 /modules/<域>/ 规则。
5. module.yaml 的 consumers 都能在 module-map.yaml 或平台域中找到。

仓库里还没有模块时输出 WARN 并返回 0（模板刚拷贝的阶段）。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

PLATFORM_CONSUMERS = {"apps", "offline", "gateway", "platform", "deploy"}


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def load_ownership(path: Path, errors: list[str]) -> dict[str, set[str]]:
    """解析 OWNERSHIP.md 的表格：模块路径 -> 归一化 owner 集合。"""
    owners: dict[str, set[str]] = {}
    if not path.is_file():
        fail(errors, f"缺少 {path}")
        return owners

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|") or "modules/" not in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        module_cell = cells[0].strip("`").strip()
        if not module_cell.startswith("modules/"):
            continue
        module_cell = module_cell.rstrip("/")
        row_owners = {
            token.strip().lstrip("@")
            for token in cells[1].replace("、", " ").split()
            if token.strip()
        }
        owners.setdefault(module_cell, set()).update(row_owners)
    return owners


def load_codeowners(path: Path, errors: list[str]) -> list[str]:
    if not path.is_file():
        fail(errors, f"缺少 {path}")
        return []
    rules: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        rules.append(line)
    return rules


def has_codeowners_rule(rules: list[str], domain: str) -> bool:
    needle = f"/modules/{domain}/"
    for rule in rules:
        pattern = rule.split()[0] if rule.split() else ""
        if pattern in (needle, needle.rstrip("/")):
            return True
    return False


def validate(root: Path, map_path: Path, docs_path: Path, codeowners_path: Path) -> list[str]:
    errors: list[str] = []
    module_files = sorted(root.glob("modules/*/*/module.yaml"))
    if not module_files:
        print("WARN: 还没有 modules/*/*/module.yaml，跳过模块一致性校验")
        return []

    if not map_path.is_file():
        fail(errors, f"缺少 {map_path}（CI 路径过滤依赖它）")
        module_map: dict = {}
    else:
        raw = yaml.safe_load(map_path.read_text(encoding="utf-8")) or {}
        module_map = raw.get("modules") or {}

    ownership = load_ownership(docs_path, errors)
    codeowners = load_codeowners(codeowners_path, errors)

    domains_seen: set[str] = set()
    for module_file in module_files:
        rel = module_file.relative_to(root).as_posix()
        parts = rel.split("/")
        if len(parts) < 4:
            fail(errors, f"{rel}: 目录层级必须是 modules/<域>/<模块>/module.yaml")
            continue
        domain = parts[1]
        domains_seen.add(domain)

        try:
            spec = yaml.safe_load(module_file.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            fail(errors, f"{rel}: YAML 解析失败: {exc}")
            continue

        name = str(spec.get("name", ""))
        if not name.startswith(f"{domain}."):
            fail(errors, f"{rel}: name={name!r} 必须以 '{domain}.' 开头")

        owner = str(spec.get("owner", "")).lstrip("@")
        if not owner:
            fail(errors, f"{rel}: 缺少 owner")

        consumers = spec.get("consumers") or []
        if not isinstance(consumers, list):
            fail(errors, f"{rel}: consumers 必须是数组")

        if domain not in module_map:
            fail(errors, f"{rel}: module-map.yaml 里没有 '{domain}'（CI 不会跑这个模块）")
        else:
            map_paths = module_map[domain].get("paths") or []
            if not any(str(p).startswith(f"modules/{domain}") for p in map_paths):
                fail(errors, f"{rel}: module-map.yaml 的 paths 没覆盖 modules/{domain}")

        row = ownership.get(f"modules/{domain}")
        if row is None:
            fail(errors, f"{rel}: docs/OWNERSHIP.md 缺少 'modules/{domain}' 行")
        elif owner and owner not in row:
            fail(
                errors,
                f"{rel}: owner={owner!r} 与 OWNERSHIP.md 的 {sorted(row)} 不一致",
            )

        if not has_codeowners_rule(codeowners, domain):
            fail(errors, f"{rel}: .github/CODEOWNERS 缺少 '/modules/{domain}/' 规则")

        known = set(module_map.keys()) | PLATFORM_CONSUMERS
        for consumer in consumers:
            if str(consumer) not in known:
                fail(errors, f"{rel}: consumer={consumer!r} 不在 module-map.yaml 或平台域中")

    # 反向：map / OWNERSHIP / CODEOWNERS 里声明了、却没有 module.yaml 的域。
    for domain in sorted(set(module_map) - domains_seen):
        fail(errors, f"module-map.yaml 声明了 '{domain}'，但 modules/{domain}/ 下没有 module.yaml")
    for module_path in sorted(ownership):
        domain = module_path.split("/")[1]
        if module_path.startswith("modules/") and domain not in domains_seen:
            fail(errors, f"OWNERSHIP.md 有 '{module_path}'，但 modules/{domain}/ 下没有模块")
    for domain in sorted(domains_seen):
        if not has_codeowners_rule(codeowners, domain):
            continue  # 已在上面逐模块报过

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--map", default="module-map.yaml")
    parser.add_argument("--docs", default="docs/OWNERSHIP.md")
    parser.add_argument("--codeowners", default=".github/CODEOWNERS")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    errors = validate(
        root,
        root / args.map,
        root / args.docs,
        root / args.codeowners,
    )

    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        print(f"FAIL: {len(errors)} 处不一致")
        return 1

    count = len(list(root.glob("modules/*/*/module.yaml")))
    print(f"OK: {count} 个模块在 module.yaml / module-map.yaml / OWNERSHIP.md / CODEOWNERS 上一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
