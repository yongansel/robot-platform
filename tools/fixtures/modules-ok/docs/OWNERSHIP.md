# 模块所有权矩阵（示例，供 validate_modules 自检）

| 模块 | Owner | 提供接口 | 消费方 | 发布节奏 | 状态 |
|---|---|---|---|---|---|
| `modules/perception` | @perception-team | `PerceptionService` | skills / cognition | 2 周 | active |
| `modules/skills` | @skills-team | `Skill` | cognition | 1 周 | active |

## 规则

1. 每个模块只有一个 owner。
2. 模块只依赖 `robot_platform.contracts`。
