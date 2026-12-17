"""微信小程序登录：用 code 换 openid（jscode2session）。"""

from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

JSCODE2SESSION = "https://api.weixin.qq.com/sns/jscode2session"


class WeChatError(Exception):
    pass


async def code2session(code: str) -> dict:
    settings = get_settings()
    if not settings.wechat_enabled:
        raise WeChatError("服务端未配置 WX_APPID / WX_SECRET，无法完成微信登录")

    params = {
        "appid": settings.wechat_appid,
        "secret": settings.wechat_secret,
        "js_code": code,
        "grant_type": "authorization_code",
    }
    try:
        async with httpx.AsyncClient(timeout=settings.wechat_timeout) as client:
            resp = await client.get(JSCODE2SESSION, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.warning("jscode2session failed: %s", exc)
        raise WeChatError("微信登录服务暂时不可用，请稍后再试") from exc

    if data.get("errcode"):
        logger.warning("jscode2session error: %s %s", data.get("errcode"), data.get("errmsg"))
        raise WeChatError(f"微信登录失败（{data.get('errcode')}）")

    openid = data.get("openid")
    if not openid:
        raise WeChatError("微信未返回 openid")

    return {
        "openid": openid,
        "session_key": data.get("session_key"),
        "unionid": data.get("unionid"),
    }