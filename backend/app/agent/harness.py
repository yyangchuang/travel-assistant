from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from langgraph.checkpoint.memory import MemorySaver

from app.agent.checkpoint import CheckpointManager
from app.agent.graph import build_graph
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class AgentResult:
    conversation_id: str
    intent: str
    reply: str
    card: dict[str, Any] | None = None
    chips: list[str] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    revision: int = 0


class TravelAgent:
    """对外的 Agent 门面：一次 run 就是一张图的一次执行，thread_id 即会话 id。"""

    def __init__(self, checkpointer: Any = None) -> None:
        self._graph = build_graph(checkpointer)

    async def run(
        self,
        *,
        message: str,
        conversation_id: str | None = None,
        prefs: dict[str, Any] | None = None,
        card: dict[str, Any] | None = None,
        emitter: Callable[[str], None] | None = None,
    ) -> AgentResult:
        conversation_id = conversation_id or str(uuid.uuid4())
        config = {"configurable": {"thread_id": conversation_id, "emitter": emitter}}

        payload: dict[str, Any] = {"user_input": message}
        if prefs is not None:
            payload["prefs"] = prefs
        if card is not None:
            payload["draft"] = card

        state = await self._graph.ainvoke(payload, config=config)
        return AgentResult(
            conversation_id=conversation_id,
            intent=state.get("intent") or "",
            reply=state.get("reply") or "",
            card=state.get("draft"),
            chips=list(state.get("chips") or []),
            citations=list(state.get("citations") or []),
            issues=list(state.get("issues") or []),
            revision=int(state.get("revision") or 0),
        )


_agent: TravelAgent | None = None
_manager: CheckpointManager | None = None


async def init_agent() -> TravelAgent:
    global _agent, _manager
    if _agent is not None:
        return _agent
    _manager = CheckpointManager()
    saver = await _manager.start()
    _agent = TravelAgent(saver)
    return _agent


def get_agent() -> TravelAgent:
    """未走 startup（例如单测）时退化为内存 checkpointer，保证随时可调用。"""
    global _agent
    if _agent is None:
        _agent = TravelAgent(MemorySaver())
    return _agent


async def shutdown_agent() -> None:
    global _agent, _manager
    if _manager is not None:
        await _manager.stop()
        _manager = None
    _agent = None