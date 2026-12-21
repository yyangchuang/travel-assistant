"""轻量登录凭证：HMAC-SHA256 签名的无状态 token，不引入额外依赖。

格式：base64url(payload).base64url(signature)，payload 含 sub（用户 ID）与 exp（过期时间戳）。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from app.core.config import get_settings


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64d(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _sign(body: str, secret: str) -> bytes:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()


def create_token(user_id: str, ttl_hours: int | None = None) -> str:
    settings = get_settings()
    ttl = (ttl_hours if ttl_hours is not None else settings.jwt_ttl_hours) * 3600
    payload = {"sub": str(user_id), "exp": int(time.time()) + ttl}
    body = _b64e(json.dumps(payload, separators=(",", ":")).encode())
    return f"{body}.{_b64e(_sign(body, settings.jwt_secret))}"


def decode_token(token: str) -> str | None:
    """校验签名与过期时间，返回 user_id；任何异常都视为未登录。"""
    try:
        body, signature = token.split(".", 1)
        secret = get_settings().jwt_secret
        if not hmac.compare_digest(_b64d(signature), _sign(body, secret)):
            return None
        payload = json.loads(_b64d(body))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        sub = payload.get("sub")
        return str(sub) if sub else None
    except Exception:
        return None