"""pick 技能骨架：consumer 示例。

只依赖 PerceptionService 契约，不知道 TOPUS 的存在。
真实实现要接 control/safety，这里只验证契约边界。
"""

from __future__ import annotations

from typing import Any

from robot_platform.contracts.perception import PerceptionService


class PickSkill:
    def __init__(self, perception: PerceptionService) -> None:
        self._perception = perception

    def execute(self, params: dict[str, Any]) -> dict[str, Any]:
        object_id = params["object_id"]
        card = self._perception.get_object_card(object_id)
        pose = self._perception.estimate_pose(object_id)
        return {
            "status": "ok",
            "object_id": object_id,
            "name": card.name,
            "target": pose.position,
            # 技能只产出意图，不直接下发执行器命令。
            "intent": {"kind": "move_to_pose", "object_id": object_id},
        }
