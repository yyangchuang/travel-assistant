from typing import Any

from pydantic import BaseModel, Field

from app.schemas.trip import TripCard


class Citation(BaseModel):
    title: str
    source: str
    snippet: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    user_id: str | None = None
    city: str | None = None
    prefs: dict[str, Any] | None = None
    # 兼容前端后续传整张卡片做增量调整
    card: TripCard | None = None


class ChatUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str | None = None
    intent: str
    reply: str
    card: TripCard | None = None
    chips: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    usage: ChatUsage | None = None
    issues: list[str] = Field(default_factory=list)


class ChatMessageOut(BaseModel):
    id: str
    role: str
    content: str
    payload: dict[str, Any] | None = None
    created_at: str | None = None


class ChatHistoryOut(BaseModel):
    conversation_id: str
    messages: list[ChatMessageOut]