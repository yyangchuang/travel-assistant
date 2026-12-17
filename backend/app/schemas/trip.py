"""与 miniprogram/pages/chat/chat.js 的 data.card 完全对齐的行程卡片契约。"""

from typing import Literal

from pydantic import BaseModel, Field

Tone = Literal["blue", "green", "amber"]
BudgetTier = Literal["economy", "comfort", "premium"]


class TripItem(BaseModel):
    no: int
    time: str
    name: str
    desc: str
    tone: Tone = "blue"


class TripDay(BaseModel):
    label: str
    date: str
    cond: str
    temp: str
    tip: str
    items: list[TripItem] = Field(default_factory=list)


class BudgetPart(BaseModel):
    k: str
    v: int
    c: str


class TripBudget(BaseModel):
    people: str
    total: str
    parts: list[BudgetPart] = Field(default_factory=list)


class MapPoint(BaseModel):
    name: str
    lat: float
    lng: float
    day: int
    category: str | None = None


class TripCard(BaseModel):
    title: str
    sub: str
    days: list[TripDay] = Field(default_factory=list)
    budget: TripBudget | None = None
    points: list[MapPoint] = Field(default_factory=list)


class TripCreate(BaseModel):
    title: str | None = None
    destination: str
    days: int = Field(default=2, ge=1, le=30)
    people: int = Field(default=2, ge=1, le=20)
    start_date: str | None = None  # YYYY-MM-DD
    budget_tier: BudgetTier = "comfort"
    prefs: dict = Field(default_factory=dict)
    conversation_id: str | None = None
    save: bool = True


class TripPatch(BaseModel):
    title: str | None = None
    status: str | None = None
    prefs: dict | None = None
    card: TripCard | None = None


class TripOut(BaseModel):
    id: str
    title: str
    destination: str
    days: int
    people: int
    budget_tier: str
    status: str
    start_date: str | None = None
    card: TripCard | None = None
    created_at: str | None = None


class TripListOut(BaseModel):
    items: list[TripOut]
    total: int