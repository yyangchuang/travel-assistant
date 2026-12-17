from __future__ import annotations

from fastapi import APIRouter

from app.agent.tools import ToolContext, run_tool
from app.schemas.translate import TranslateOut, TranslateRequest

router = APIRouter(prefix="/translate", tags=["translate"])


@router.post("", response_model=TranslateOut)
async def translate(payload: TranslateRequest) -> TranslateOut:
    result = await run_tool(
        "translate.text",
        {"text": payload.text, "target": payload.target, "source": payload.source, "city": payload.city},
        ToolContext(city=payload.city or ""),
    )
    if not result.ok:
        return TranslateOut(
            source_text=payload.text,
            translated=payload.text,
            source_lang=payload.source or "zh",
            target_lang=payload.target,
            engine="error",
            notes=[result.error or "翻译失败"],
        )
    return TranslateOut.model_validate(result.data)