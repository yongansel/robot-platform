"""模块之间唯一允许依赖的接口层。

规则：模块只 import 本包，不 import 其他模块的 src/ 实现。
"""

from robot_platform.contracts.perception import (
    ObjectCard,
    PerceptionService,
    Pose6D,
    Scene,
)
from robot_platform.contracts.tools import (
    ToolGateway,
    ToolKind,
    ToolProvider,
    ToolResult,
    ToolSpec,
)

__all__ = [
    "ObjectCard",
    "PerceptionService",
    "Pose6D",
    "Scene",
    "ToolGateway",
    "ToolKind",
    "ToolProvider",
    "ToolResult",
    "ToolSpec",
]
