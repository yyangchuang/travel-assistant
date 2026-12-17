from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.db import ping

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "env": settings.env,
        "db": "configured" if settings.db_enabled else "disabled",
        "llm": "deepseek" if settings.llm_enabled else "template-fallback",
        "weather": "qweather" if settings.weather_api_key else "mock",
        "wechat": "configured" if settings.wechat_enabled else "disabled",
    }


@router.get("/health/ready")
async def ready() -> dict:
    settings = get_settings()
    if not settings.db_enabled:
        return {"status": "ready", "db": False, "mode": "no-database"}
    ok = await ping()
    return {"status": "ready" if ok else "degraded", "db": ok}