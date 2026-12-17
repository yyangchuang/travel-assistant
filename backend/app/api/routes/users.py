from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.models import User
from app.schemas.user import LoginRequest, PrefsUpdate, UserOut
from app.services.wechat import WeChatError, code2session

router = APIRouter(prefix="/users", tags=["users"])


def _out(user: User) -> UserOut:
    return UserOut(
        id=str(user.id),
        openid=user.openid,
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        prefs=user.prefs or {},
    )


async def _by_openid(session: AsyncSession, openid: str) -> User | None:
    result = await session.execute(select(User).where(User.openid == openid))
    return result.scalar_one_or_none()


@router.post("/login", response_model=UserOut)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_session)) -> UserOut:
    openid = payload.openid
    if not openid and payload.code:
        try:
            wx_session = await code2session(payload.code)
        except WeChatError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        openid = wx_session["openid"]
    if not openid:
        raise HTTPException(status_code=422, detail="需要 code 或 openid")

    user = await _by_openid(session, openid)
    if user is None:
        user = User(
            openid=openid,
            nickname=payload.nickname,
            avatar_url=payload.avatar_url,
            prefs={},
        )
        session.add(user)
    else:
        if payload.nickname:
            user.nickname = payload.nickname
        if payload.avatar_url:
            user.avatar_url = payload.avatar_url
    await session.flush()
    return _out(user)


@router.get("/me", response_model=UserOut)
async def me(
    x_openid: str | None = Header(default=None, alias="X-Openid"),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    if not x_openid:
        raise HTTPException(status_code=401, detail="缺少 X-Openid")
    user = await _by_openid(session, x_openid)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在，请先登录")
    return _out(user)


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: PrefsUpdate,
    x_openid: str | None = Header(default=None, alias="X-Openid"),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    if not x_openid:
        raise HTTPException(status_code=401, detail="缺少 X-Openid")
    user = await _by_openid(session, x_openid)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在，请先登录")

    if payload.nickname is not None:
        user.nickname = payload.nickname
    if payload.avatar_url is not None:
        user.avatar_url = payload.avatar_url
    if payload.prefs is not None:
        user.prefs = {**(user.prefs or {}), **payload.prefs}
    await session.flush()
    return _out(user)