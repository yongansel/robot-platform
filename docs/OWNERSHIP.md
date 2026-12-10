# 模块所有权矩阵

> 试点期 owner 统一为 `@yongansel`；拆团队时再按域分配。

| 模块 | Owner | 提供接口 | 消费方 | 发布节奏 | 状态 |
|---|---|---|---|---|---|
| `modules/perception` | @yongansel | `PerceptionService`, `ToolProvider` | skills / apps | 2 周 | beta |
| `modules/skills` | @yongansel | `Skill` | apps | 1 周 | beta |

## 规则

1. 每个模块只有一个 owner。
2. 模块只依赖 `robot_platform.contracts`。
3. owner 变更必须同时更新 `module.yaml`、本文件与 `.github/CODEOWNERS`。
