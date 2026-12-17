from __future__ import annotations

from fastapi import APIRouter

from app.agent.tools.faq import answer_question
from app.schemas.chat import Citation
from app.schemas.faq import FaqOut, FaqRequest

router = APIRouter(prefix="/faq", tags=["faq"])


@router.post("", response_model=FaqOut)
async def faq(payload: FaqRequest) -> FaqOut:
    data = answer_question(payload.question, payload.city)
    return FaqOut(
        answer=data["answer"],
        citations=[Citation.model_validate(item) for item in data["citations"]],
        matched=data["matched"],
        engine=data["engine"],
    )