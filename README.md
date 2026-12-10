# robot-platform

机器人 AI 原生平台的代码仓库骨架（v0.1）。

设计依据：`../robot-platform-architecture/ARCHITECTURE.md` v0.3。

## 目录

```text
robot-platform/
├── robot_platform/              # 平台层（概念目录 platform/ 的 Python 实现）
│   └── contracts/               # 模块唯一允许依赖的契约
│       ├── perception.py        # PerceptionService / Pose6D / Scene
│       └── tools.py             # ToolSpec / ToolProvider / ToolGateway
├── gateway/                     # MCP Gateway（进程内骨架）
│   ├── server.py
│   └── tests/
├── modules/                     # 模块（独立构建/发布单元）
│   ├── perception/topus/        # provider 示例
│   └── skills/pick/             # consumer 示例
├── tests/contract/              # 跨模块契约测试
├── pyproject.toml
└── AGENTS.md
```

> **为什么不是 `platform/`**：标准库有 `platform` 模块。仓库根一旦出现
> `platform/__init__.py`，会 shadow 标准库，pytest 插件和 zstandard 会加载失败。
> 目录概念仍是「平台层」，Python 包名用 `robot_platform`。

## 快速开始

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows；Linux/macOS 用 source .venv/bin/activate
pip install -e ".[dev]"

pytest                        # 全部测试
pytest tests/contract         # 只跑契约测试
ruff check .
mypy robot_platform gateway
```

## 当前边界（v0.1）

已做：契约、网关分发、fail-closed、dry-run、provider/consumer 契约测试。
未做：真实 MCP server、鉴权/限流/审计、控制与安全内核、模块发布、CI 治理落地。

## 治理

合入流程见 `../robot-platform-architecture/ai-development/`：
开放提交 + AI 审核 + **具体的人最终确认**；AI 不审批、不直接 push main。
