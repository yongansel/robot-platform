#!/usr/bin/env bash
# 创建 GitHub 标签。
# 默认 dry-run，只打印命令；加 --apply 才真正执行。
set -euo pipefail

APPLY=0
if [ "${1:-}" = "--apply" ]; then
  APPLY=1
fi

if ! command -v gh >/dev/null 2>&1; then
  echo "ERROR: gh CLI not found" >&2
  exit 1
fi

TMP="$(mktemp)"
python - "$TMP" <<'PY'
import sys
import yaml

with open("labels.yml", encoding="utf-8") as f:
    data = yaml.safe_load(f)

with open(sys.argv[1], "w", encoding="utf-8") as out:
    for label in data["labels"]:
        out.write("{}\t{}\t{}\n".format(
            label["name"].strip(),
            label["color"].strip(),
            label["description"].strip(),
        ))
PY

while IFS=$'\t' read -r name color desc; do
  desc="${desc%$'\r'}"
  if [ "$APPLY" -eq 1 ]; then
    gh label create "$name" --color "$color" --description "$desc" --force
  else
    printf 'gh label create %q --color %q --description %q --force\n' "$name" "$color" "$desc"
  fi
done < "$TMP"

rm -f "$TMP"
echo "Done. Use --apply to create labels."
