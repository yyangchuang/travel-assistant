from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ToolContext:
    city: str = ""
    start_date: date | None = None
    days: int = 2
    people: int = 2
    budget_tier: str = "comfort"
    prefs: dict[str, Any] = field(default_factory=dict)
    draft: dict[str, Any] | None = None
    history: list[Any] = field(default_factory=list)


@dataclass
class ToolResult:
    ok: bool = True
    data: dict[str, Any] = field(default_factory=dict)
    citations: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "data": self.data, "citations": self.citations, "error": self.error}


@dataclass
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[[BaseModel, ToolContext], Awaitable[ToolResult]]

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.args_model.model_json_schema(),
            },
        }


TOOLS: dict[str, ToolSpec] = {}


def register_tool(name: str, description: str, args_model: type[BaseModel]):
    def decorator(handler: Callable[[BaseModel, ToolContext], Awaitable[ToolResult]]):
        TOOLS[name] = ToolSpec(name=name, description=description, args_model=args_model, handler=handler)
        return handler

    return decorator


async def run_tool(name: str, raw_args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    spec = TOOLS.get(name)
    if spec is None:
        return ToolResult(ok=False, error=f"未注册的工具: {name}")
    try:
        args = spec.args_model.model_validate(raw_args or {})
    except ValidationError as exc:
        logger.warning("tool %s args invalid: %s", name, exc)
        return ToolResult(ok=False, error=f"参数不合法: {exc.errors()[:1]}")
    try:
        return await spec.handler(args, ctx)
    except Exception as exc:  # 工具失败不应炸掉整条链路
        logger.exception("tool %s failed", name)
        return ToolResult(ok=False, error=str(exc))


async def run_stage(calls: list[tuple[str, dict[str, Any]]], ctx: ToolContext) -> dict[str, ToolResult]:
    """同一阶段内的工具并行执行。"""
    names = [name for name, _ in calls]
    results = await asyncio.gather(*(run_tool(name, args, ctx) for name, args in calls))
    return dict(zip(names, results, strict=False))


def tool_schemas() -> list[dict[str, Any]]:
    return [spec.openai_schema() for spec in TOOLS.values()]