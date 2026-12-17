from pydantic import BaseModel, Field

from app.schemas.trip import BudgetTier, TripBudget


class BudgetRequest(BaseModel):
    city: str | None = None
    days: int = Field(default=2, ge=1, le=30)
    people: int = Field(default=2, ge=1, le=20)
    tier: BudgetTier = "comfort"
    include_hotel: bool = True


class BudgetOut(BaseModel):
    tier: str
    per_person_per_day: int
    total_low: int
    total_high: int
    budget: TripBudget
    breakdown: dict[str, int] = Field(default_factory=dict)
    note: str | None = None