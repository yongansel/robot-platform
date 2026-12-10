"""Provider 契约测试：provider 必须满足 robot_platform.contracts。

任何模块改实现后，这个测试失败就说明契约被破坏。
"""

from modules.perception.topus.service import TopusService
from robot_platform.contracts.perception import PerceptionService, Pose6D, Scene
from robot_platform.contracts.tools import ToolKind, ToolProvider


def test_provider_implements_perception_contract() -> None:
    service = TopusService()
    assert isinstance(service, PerceptionService)

    scene = service.query_scene()
    assert isinstance(scene, Scene)
    assert scene.objects

    card = service.get_object_card("obj_1")
    assert card.id == "obj_1"
    assert 0.0 <= card.confidence <= 1.0

    pose = service.estimate_pose("obj_1")
    assert isinstance(pose, Pose6D)
    assert len(pose.position) == 3
    assert len(pose.orientation) == 4


def test_provider_implements_tool_contract_and_is_read_only() -> None:
    service = TopusService()
    assert isinstance(service, ToolProvider)
    assert service.name == "perception.topus"

    specs = service.list_tools()
    assert specs, "provider 必须至少暴露一个工具"
    assert all(spec.kind is ToolKind.READ for spec in specs), "感知模块不得暴露写工具"

    result = service.call("perception.get_object_card", {"object_id": "obj_1"})
    assert result.ok is True
    assert result.data.name == "十字螺丝刀"


def test_provider_rejects_unknown_tool() -> None:
    service = TopusService()
    result = service.call("perception.delete_everything", {})
    assert result.ok is False
    assert "unknown tool" in (result.error or "")
