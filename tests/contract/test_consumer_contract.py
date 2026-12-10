"""Consumer 契约测试：consumer 只能通过契约使用 provider。

用 Fake provider 验证：把 provider 换成任何满足契约的实现，consumer 都必须能跑。
"""

from modules.skills.pick.skill import PickSkill
from robot_platform.contracts.perception import ObjectCard, PerceptionService, Pose6D, Scene


class FakePerception:
    """只实现契约的假 provider；不需要 TOPUS、相机或模型。"""

    def query_scene(self, roi: str | None = None) -> Scene:
        return Scene(
            frame_id="world",
            objects=[ObjectCard(id="obj_1", name="十字螺丝刀", confidence=0.97)],
        )

    def get_object_card(self, object_id: str) -> ObjectCard:
        return ObjectCard(id=object_id, name="十字螺丝刀", confidence=0.97)

    def estimate_pose(self, object_id: str) -> Pose6D:
        return Pose6D(position=(0.4, 0.0, 0.0), orientation=(0.0, 0.0, 0.0, 1.0))


def test_pick_skill_uses_only_contract() -> None:
    fake = FakePerception()
    assert isinstance(fake, PerceptionService)

    result = PickSkill(fake).execute({"object_id": "obj_1"})
    assert result["status"] == "ok"
    assert result["name"] == "十字螺丝刀"
    # 技能只产出意图，不下发执行器命令。
    assert result["intent"]["kind"] == "move_to_pose"
