from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.harness import TravelAgent, get_agent
from app.core.db import get_session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    factory = get_session_factory()
    if factory is None:
        raise HTTPException(status_code=503, detail="数据库未配置，当前为无库模式")
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def optional_session() -> AsyncIterator[AsyncSession | None]:
    factory = get_session_factory()
    if factory is None:
        yield None
        return
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def agent_dep() -> TravelAgent:
    return get_agent()


def parse_uuid(value: str | None, field: str = "id") -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{field} 不是合法的 UUID") from exc