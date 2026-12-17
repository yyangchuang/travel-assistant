from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent.harness import init_agent, shutdown_agent
from app.api.router import api_router
from app.core.config import get_settings
from app.core.db import dispose, ping
from app.core.logging import get_logger, setup_logging

settings = get_settings()
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("启动 %s v%s (env=%s)", settings.app_name, settings.app_version, settings.env)
    if settings.db_enabled:
        logger.info("数据库连通性: %s", "ok" if await ping() else "unreachable")
    else:
        logger.warning("未配置 DATABASE_URL，以无库模式运行（对话可用，行程不落库）")
    await init_agent()
    try:
        yield
    finally:
        await shutdown_agent()
        await dispose()
        logger.info("已关闭")


app = FastAPI(
    title="旅游助手 Agent API",
    version=settings.app_version,
    lifespan=lifespan,
    debug=settings.debug,
)

_origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/")
async def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "api": settings.api_prefix,
        "docs": "/docs",
    }