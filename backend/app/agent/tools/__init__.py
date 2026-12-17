from importlib import import_module

from app.agent.tools.registry import (
    TOOLS,
    ToolContext,
    ToolResult,
    register_tool,
    run_stage,
    run_tool,
    tool_schemas,
)

# 导入即注册（顺序无关，registry 负责收集）
for _module in ("budget", "faq", "itinerary", "mapdata", "recommend", "translate", "weather"):
    import_module(f"{__name__}.{_module}")

__all__ = [
    "TOOLS",
    "ToolContext",
    "ToolResult",
    "register_tool",
    "run_stage",
    "run_tool",
    "tool_schemas",
]