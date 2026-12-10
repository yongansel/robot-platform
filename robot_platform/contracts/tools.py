"""MCP 工具契约 v0.1。

模块通过 MCP tools 暴露能力，Agent 只调工具、不碰底层实现；
MCP Gateway 是所有工具调用的唯一入口（鉴权/限流/审计/dry-run）。

安全约定：
- 未知工具一律拒绝（fail-closed）。
- 写工具必须支持 dry-run，dry-run 时不得产生副作用。
- 只有 control/safety 能提供 estop 类工具。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol, runtime_checkable


class ToolKind(str, Enum):
    READ = "read"
    WRITE = "write"
    ESTOP = "estop"


@dataclass(frozen=True)
class ToolSpec:
    """工具声明。name 用 ``<模块>.<动作>`` 形式，全局唯一。"""

    name: str
    kind: ToolKind
    description: str = ""
    input_schema: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolResult:
    """工具调用结果。失败必须显式 ok=False，不抛异常给 Agent。"""

    ok: bool
    data: Any = None
    error: str | None = None
    dry_run: bool = False


@runtime_checkable
class ToolProvider(Protocol):
    """工具提供方（每个模块实现一个）。"""

    @property
    def name(self) -> str: ...

    def list_tools(self) -> tuple[ToolSpec, ...]: ...

    def call(
        self, tool: str, arguments: Mapping[str, Any] | None = None
    ) -> ToolResult: ...


@runtime_checkable
class ToolGateway(Protocol):
    """工具网关（唯一入口）。"""

    def register(self, provider: ToolProvider) -> None: ...

    def list_tools(self) -> tuple[ToolSpec, ...]: ...

    def call(
        self,
        tool: str,
        arguments: Mapping[str, Any] | None = None,
        dry_run: bool = False,
    ) -> ToolResult: ...
