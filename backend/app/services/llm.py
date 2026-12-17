"""DeepSeek LLM 封装：走 OpenAI 兼容端点，未配置 KEY 时返回 None 由模板兜底。"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@lru_cache
def get_llm() -> ChatOpenAI | None:
    settings = get_settings()
    if not settings.llm_enabled:
        return None
    return ChatOpenAI(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=settings.llm_temperature,
        timeout=settings.llm_timeout,
        max_retries=settings.llm_max_retries,
    )


def _messages(system: str, user: str) -> list:
    return [SystemMessage(content=system), HumanMessage(content=user)]


async def complete_text(system: str, user: str) -> str | None:
    llm = get_llm()
    if llm is None:
        return None
    try:
        result = await llm.ainvoke(_messages(system, user))
        text = result.content if isinstance(result.content, str) else str(result.content)
        return text.strip() or None
    except Exception as exc:
        logger.warning("llm complete failed: %s", exc)
        return None


async def stream_text(system: str, user: str, emitter: Callable[[str], None] | None = None) -> str | None:
    """逐 token 回调 emitter；失败返回 None 让调用方用模板兜底。"""
    llm = get_llm()
    if llm is None:
        return None
    chunks: list[str] = []
    try:
        async for chunk in llm.astream(_messages(system, user)):
            piece = chunk.content
            if not isinstance(piece, str) or not piece:
                continue
            chunks.append(piece)
            if emitter is not None:
                emitter(piece)
        text = "".join(chunks).strip()
        return text or None
    except Exception as exc:
        logger.warning("llm stream failed: %s", exc)
        return None