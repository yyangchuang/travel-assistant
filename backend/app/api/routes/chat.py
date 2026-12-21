from __future__ import annotations

import asyncio
import uuid
from typing import Any

import orjson
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.harness import AgentResult, TravelAgent
from app.api.deps import agent_dep, current_user_id, get_session, parse_uuid
from app.core.db import get_session_factory, session_scope
from app.core.logging import get_logger
from app.models import Conversation, Message
from app.schemas.chat import ChatHistoryOut, ChatMessageOut, ChatRequest, ChatResponse, Citation
from app.schemas.trip import TripCard
from app.services.trip_store import save_trip_from_card

logger = get_logger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


def _prefs_of(payload: ChatRequest) -> dict[str, Any] | None:
    prefs = dict(payload.prefs or {})
    if payload.city:
        prefs["city"] = payload.city
    return prefs or None


def _conversation_id(payload: ChatRequest) -> uuid.UUID:
    return parse_uuid(payload.conversation_id, "conversation_id") or uuid.uuid4()


async def persist_turn(
    conversation_id: uuid.UUID,
    message: str,
    result: AgentResult,
    user_id: uuid.UUID | None,
) -> str | None:
    """有库才落库；无库模式下静默跳过，不阻塞对话。"""
    if get_session_factory() is None:
        return None
    try:
        async with session_scope() as session:
            conversation = await session.get(Conversation, conversation_id)
            if conversation is None:
                conversation = Conversation(id=conversation_id, user_id=user_id, title=message[:40])
                session.add(conversation)
                await session.flush()
            elif conversation.user_id is None and user_id is not None:
                conversation.user_id = user_id
            session.add(Message(conversation_id=conversation_id, role="user", content=message))
            assistant = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=result.reply,
                payload={
                    "intent": result.intent,
                    "card": result.card,
                    "chips": result.chips,
                    "citations": result.citations,
                },
            )
            session.add(assistant)
            await session.flush()
            if result.card:
                await save_trip_from_card(
                    session,
                    card=result.card,
                    conversation_id=conversation_id,
                    user_id=user_id,
                )
            return str(assistant.id)
    except Exception as exc:
        logger.warning("persist chat turn failed: %s", exc)
        return None


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    user_id: uuid.UUID = Depends(current_user_id),
    agent: TravelAgent = Depends(agent_dep),
) -> ChatResponse:
    conversation_id = _conversation_id(payload)
    card = payload.card.model_dump() if payload.card else None

    result = await agent.run(
        message=payload.message,
        conversation_id=str(conversation_id),
        prefs=_prefs_of(payload),
        card=card,
    )
    message_id = await persist_turn(conversation_id, payload.message, result, user_id)

    return ChatResponse(
        conversation_id=str(conversation_id),
        message_id=message_id,
        intent=result.intent,
        reply=result.reply,
        card=TripCard.model_validate(result.card) if result.card else None,
        chips=result.chips,
        citations=[Citation.model_validate(item) for item in result.citations],
        issues=result.issues,
    )


@router.post("/stream")
async def chat_stream(
    payload: ChatRequest,
    user_id: uuid.UUID = Depends(current_user_id),
    agent: TravelAgent = Depends(agent_dep),
) -> StreamingResponse:
    conversation_id = _conversation_id(payload)
    card = payload.card.model_dump() if payload.card else None

    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
    streamed = {"count": 0}

    def emitter(text: str) -> None:
        if not text:
            return
        streamed["count"] += 1
        queue.put_nowait({"event": "token", "data": {"text": text}})

    async def worker() -> None:
        try:
            result = await agent.run(
                message=payload.message,
                conversation_id=str(conversation_id),
                prefs=_prefs_of(payload),
                card=card,
                emitter=emitter,
            )
            message_id = await persist_turn(conversation_id, payload.message, result, user_id)

            if streamed["count"] == 0 and result.reply:
                queue.put_nowait({"event": "token", "data": {"text": result.reply}})
            if result.card:
                queue.put_nowait({"event": "card", "data": {"card": result.card}})
            queue.put_nowait({"event": "chips", "data": {"items": result.chips}})
            queue.put_nowait(
                {
                    "event": "done",
                    "data": {
                        "conversation_id": str(conversation_id),
                        "message_id": message_id,
                        "intent": result.intent,
                        "citations": result.citations,
                        "issues": result.issues,
                    },
                }
            )
        except Exception as exc:  # 保证前端一定收到终止事件
            logger.exception("chat stream failed")
            queue.put_nowait({"event": "error", "data": {"message": str(exc)}})
        finally:
            queue.put_nowait(None)

    task = asyncio.create_task(worker())

    async def event_stream():
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                yield f"event: {item['event']}\ndata: {orjson.dumps(item['data']).decode()}\n\n"
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@router.get("/history", response_model=ChatHistoryOut)
async def history(
    conversation_id: str = Query(..., description="会话 id"),
    user_id: uuid.UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> ChatHistoryOut:
    conv_id = parse_uuid(conversation_id, "conversation_id")
    if conv_id is None:
        raise HTTPException(status_code=422, detail="conversation_id 不能为空")

    conversation = await session.get(Conversation, conv_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if conversation.user_id is not None and conversation.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权访问该会话")

    rows = (
        await session.execute(
            select(Message).where(Message.conversation_id == conv_id).order_by(Message.created_at)
        )
    ).scalars().all()

    return ChatHistoryOut(
        conversation_id=str(conv_id),
        messages=[
            ChatMessageOut(
                id=str(row.id),
                role=row.role,
                content=row.content,
                payload=row.payload,
                created_at=row.created_at.isoformat() if row.created_at else None,
            )
            for row in rows
        ],
    )