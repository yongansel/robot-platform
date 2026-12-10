"""Gateway 契约测试：唯一入口、fail-closed、dry-run 无副作用。

gateway 是 ToolGateway 的 consumer：它只依赖机器人契约包，不 import 任何模块实现。
"""

import pytest

from gateway.server import InMemoryGateway
from modules.perception.topus.service import TopusService
from robot_platform.contracts.tools import ToolGateway, ToolKind, ToolResult, ToolSpec


class RecordingWriteProvider:
    """写工具 provider：记录是否真的执行过。"""

    name = "test.writer"

    def __init__(self) -> None:
        self.executed = 0

    def list_tools(self) -> tuple[ToolSpec, ...]:
        return (ToolSpec(name="test.write", kind=ToolKind.WRITE, description="写测试"),)

    def call(self, tool: str, arguments=None) -> ToolResult:
        if tool != "test.write":
            return ToolResult(ok=False, error=f"unknown tool: {tool}")
        self.executed += 1
        return ToolResult(ok=True, data={"written": True})


def test_gateway_implements_contract() -> None:
    assert isinstance(InMemoryGateway(), ToolGateway)


def test_gateway_lists_and_dispatches() -> None:
    gw = InMemoryGateway()
    gw.register(TopusService())

    names = {spec.name for spec in gw.list_tools()}
    assert "perception.query_scene" in names

    result = gw.call("perception.query_scene", {})
    assert result.ok is True


def test_gateway_fails_closed_on_unknown_tool() -> None:
    gw = InMemoryGateway()
    result = gw.call("nothing.here", {})
    assert result.ok is False
    assert "unknown tool" in (result.error or "")


def test_gateway_dry_run_does_not_execute_write() -> None:
    gw = InMemoryGateway()
    provider = RecordingWriteProvider()
    gw.register(provider)

    result = gw.call("test.write", {"value": 1}, dry_run=True)
    assert result.ok is True
    assert result.dry_run is True
    assert provider.executed == 0, "dry-run 绝不允许产生副作用"


def test_gateway_rejects_duplicate_tool() -> None:
    gw = InMemoryGateway()
    gw.register(TopusService())
    with pytest.raises(ValueError):
        gw.register(TopusService())
