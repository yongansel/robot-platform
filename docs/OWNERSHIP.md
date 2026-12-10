# 模块所有权矩阵

> Owner 目前是占位符 `@REPLACE-WITH-GITHUB-HANDLE`。挂 GitHub 前必须替换为真实团队/账号，
> 否则 CODEOWNERS 不生效；`tools/validate_repo.py` 会对占位符报 WARN。

| 模块 | Owner | 提供接口 | 消费方 | 发布节奏 | 状态 |
|---|---|---|---|---|---|
| `modules/perception` | @REPLACE-WITH-GITHUB-HANDLE | `PerceptionService`, `ToolProvider` | skills / apps | 2 周 | beta |
| `modules/skills` | @REPLACE-WITH-GITHUB-HANDLE | `Skill` | apps | 1 周 | beta |

## 规则

1. 每个模块只有一个 owner。
2. 模块只依赖 `robot_platform.contracts`。
3. owner 变更必须同时更新 `module.yaml`、本文件与 `.github/CODEOWNERS`。
