"""TOPUS 感知 provider 骨架。

只实现 robot_platform.contracts 中的接口，不暴露内部实现细节。
真实实现接相机、模型推理和 registry，这里用确定性假数据把契约跑通。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from robot_platform.contracts.perception import ObjectCard, Pose6D, Scene
from robot_platform.contracts.tools import ToolKind, ToolResult, ToolSpec

_OBJECTS = {
    "obj_1": ObjectCard(id="obj_1", name="十字螺丝刀", confidence=0.97),
}


class TopusService:
    """感知 provider：同时实现 PerceptionService 与 ToolProvider。"""

    name = "perception.topus"

    def query_scene(self, roi: str | None = None) -> Scene:
        return Scene(frame_id="world", objects=list(_OBJECTS.values()))

    def get_object_card(self, object_id: str) -> ObjectCard:
        card = _OBJECTS.get(object_id)
        if card is None:
            raise KeyError(f"unknown object: {object_id}")
        return card

    def estimate_pose(self, object_id: str) -> Pose6D:
        if object_id not in _OBJECTS:
            raise KeyError(f"unknown object: {object_id}")
        return Pose6D(
            position=(0.42, -0.11, 0.03),
            orientation=(0.0, 0.0, 0.0, 1.0),
            frame_id="world",
            confidence=0.93,
        )

    # --- ToolProvider ---

    def list_tools(self) -> tuple[ToolSpec, ...]:
        return (
            ToolSpec(
                name="perception.query_scene",
                kind=ToolKind.READ,
                description="查询当前场景中的物体",
            ),
            ToolSpec(
                name="perception.get_object_card",
                kind=ToolKind.READ,
                description="读取物体档案（尺寸/重心/禁区）",
                input_schema={"object_id": "str"},
            ),
            ToolSpec(
                name="perception.estimate_pose",
                kind=ToolKind.READ,
                description="估计 6D 位姿",
                input_schema={"object_id": "str"},
            ),
        )

    def call(self, tool: str, arguments: Mapping[str, Any] | None = None) -> ToolResult:
        args = dict(arguments or {})
        if tool == "perception.query_scene":
            scene = self.query_scene(args.get("roi"))
            return ToolResult(ok=True, data=scene)
        if tool == "perception.get_object_card":
            try:
                return ToolResult(ok=True, data=self.get_object_card(str(args["object_id"])))
            except (KeyError, TypeError) as exc:
                return ToolResult(ok=False, error=str(exc))
        if tool == "perception.estimate_pose":
            try:
                return ToolResult(ok=True, data=self.estimate_pose(str(args["object_id"])))
            except (KeyError, TypeError) as exc:
                return ToolResult(ok=False, error=str(exc))
        return ToolResult(ok=False, error=f"unknown tool: {tool}")
