"""MCP Gateway 骨架。

当前只实现进程内注册与分发，用于把契约跑通：
- 工具发现（list_tools）
- 唯一入口调用（call）
- 未知工具 fail-closed
- 写工具 dry-run 不产生副作用

后续按架构 §6 扩展：鉴权、限流、审计 trace、allow/ask/deny 策略、路由。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from robot_platform.contracts.tools import (
    ToolGateway,
    ToolKind,
    ToolProvider,
    ToolResult,
    ToolSpec,
)


class InMemoryGateway(ToolGateway):
    """最小可用网关：一个进程内注册表，不落盘、不联网。"""

    def __init__(self) -> None:
        self._providers: dict[str, ToolProvider] = {}
        self._tools: dict[str, tuple[ToolSpec, ToolProvider]] = {}

    def register(self, provider: ToolProvider) -> None:
        if provider.name in self._providers:
            raise ValueError(f"provider already registered: {provider.name}")

        specs = tuple(provider.list_tools())
        for spec in specs:
            if spec.name in self._tools:
                raise ValueError(f"tool already registered: {spec.name}")
        # 先全部校验，再写入，避免注册到一半留下脏状态。
        self._providers[provider.name] = provider
        for spec in specs:
            self._tools[spec.name] = (spec, provider)

    def list_tools(self) -> tuple[ToolSpec, ...]:
        return tuple(spec for spec, _ in self._tools.values())

    def call(
        self,
        tool: str,
        arguments: Mapping[str, Any] | None = None,
        dry_run: bool = False,
    ) -> ToolResult:
        entry = self._tools.get(tool)
        if entry is None:
            # fail-closed：不认识就拒绝，绝不转发。
            return ToolResult(ok=False, error=f"unknown tool: {tool}", dry_run=dry_run)

        spec, provider = entry
        if dry_run and spec.kind is not ToolKind.READ:
            return ToolResult(ok=True, data={"would_call": tool}, dry_run=True)

        try:
            return provider.call(tool, arguments)
        except Exception as exc:  # noqa: BLE001 - 网关边界必须把异常转成结果
            return ToolResult(ok=False, error=f"{type(exc).__name__}: {exc}", dry_run=dry_run)
