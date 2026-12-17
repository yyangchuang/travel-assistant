from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class TravelState(TypedDict, total=False):
    """在图上流转的状态；messages 走 add_messages，可被 checkpointer 持久化。"""

    messages: Annotated[list[AnyMessage], add_messages]
    user_input: str
    intent: str
    entities: dict[str, Any]
    prefs: dict[str, Any]
    plan: list[list[str]]
    tool_results: dict[str, Any]
    draft: dict[str, Any] | None
    reply: str
    chips: list[str]
    citations: list[dict[str, Any]]
    issues: list[str]
    revision: int
    retry: bool