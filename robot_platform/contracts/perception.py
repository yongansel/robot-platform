"""感知契约 v0.1。

提供方：modules/perception/*
消费方：modules/skills/*、modules/cognition/*、apps/*

契约只描述行为，不含实现。不兼容变更必须升主版本。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class ObjectCard:
    """物体档案：尺寸/重心/禁区等静态信息。"""

    id: str
    name: str
    confidence: float


@dataclass(frozen=True)
class Pose6D:
    """6D 位姿：位置（米）+ 四元数（x, y, z, w）。"""

    position: tuple[float, float, float]
    orientation: tuple[float, float, float, float]
    frame_id: str = "world"
    confidence: float = 0.0


@dataclass(frozen=True)
class Scene:
    """某一时刻的结构化场景。所有条目都应带 evidence。"""

    frame_id: str
    objects: list[ObjectCard]


@runtime_checkable
class PerceptionService(Protocol):
    """模块之间唯一允许依赖的感知接口。只读，不控制执行器。"""

    def query_scene(self, roi: str | None = None) -> Scene: ...

    def get_object_card(self, object_id: str) -> ObjectCard: ...

    def estimate_pose(self, object_id: str) -> Pose6D: ...
