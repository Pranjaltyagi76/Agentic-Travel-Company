from dataclasses import (
    dataclass,
    field
)

from typing import (
    Any,
    Dict
)


@dataclass
class ToolResponse:

    success: bool

    tool_name: str

    source: str

    data: Any = None

    error: str = ""

    execution_time: float = 0.0

    metadata: Dict = field(

        default_factory=dict

    )