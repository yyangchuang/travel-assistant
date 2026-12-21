from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.harness import TravelAgent, get_agent
from app.core.db import get_session_factory
from app.core.security import decode_token
from app.models import User


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


async def current_user_id(authorization: str | None = Header(default=None)) -> uuid.UUID:
    """只校验签名，不查库：无库模式下也能完成鉴权。"""
    token = _bearer_token(authorization)
    subject = decode_token(token) if token else None
    if not subject:
        raise HTTPException(
            status_code=401,
            detail="未登录或登录已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return uuid.UUID(subject)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="登录状态无效") from exc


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


async def current_user(
    user_id: uuid.UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在，请重新登录")
    return user


def agent_dep() -> TravelAgent:
    return get_agent()


def parse_uuid(value: str | None, field: str = "id") -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{field} 不是合法的 UUID") from exc