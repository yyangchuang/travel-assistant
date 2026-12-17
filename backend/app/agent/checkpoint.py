from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class CheckpointManager:
    """有 DATABASE_URL 时用 Postgres 持久化（连接池自动重连），否则退化为进程内内存。"""

    def __init__(self) -> None:
        self._pool: Any = None
        self._saver: Any = None

    async def start(self) -> Any:
        settings = get_settings()
        if not settings.psycopg_dsn:
            logger.info("未配置 DATABASE_URL，LangGraph checkpoint 使用内存模式")
            self._saver = MemorySaver()
            return self._saver

        try:
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
            from psycopg_pool import AsyncConnectionPool

            self._pool = AsyncConnectionPool(
                conninfo=settings.psycopg_dsn,
                min_size=1,
                max_size=settings.db_pool_size,
                open=False,
                reconnect_timeout=30,
                kwargs={"autocommit": True, "prepare_threshold": 0, "connect_timeout": 10},
            )
            await self._pool.open(wait=True, timeout=20)
            saver = AsyncPostgresSaver(self._pool)
            await saver.setup()
            self._saver = saver
            logger.info("LangGraph checkpoint 使用 Postgres 持久化（连接池）")
        except Exception as exc:
            logger.warning("Postgres checkpoint 初始化失败，降级为内存模式: %s", exc)
            await self._close_pool()
            self._saver = MemorySaver()
        return self._saver

    async def _close_pool(self) -> None:
        if self._pool is not None:
            try:
                await self._pool.close()
            except Exception:
                pass
            self._pool = None

    async def stop(self) -> None:
        await self._close_pool()
        self._saver = None

    @property
    def saver(self) -> Any:
        return self._saver