from __future__ import annotations

from fastapi import APIRouter

from app.agent.tools.budget import estimate_budget
from app.schemas.budget import BudgetOut, BudgetRequest

router = APIRouter(prefix="/budget", tags=["budget"])


@router.post("/estimate", response_model=BudgetOut)
async def estimate(payload: BudgetRequest) -> BudgetOut:
    data = estimate_budget(
        days=payload.days,
        people=payload.people,
        tier=payload.tier,
        city=payload.city,
        include_hotel=payload.include_hotel,
    )
    return BudgetOut.model_validate(data)