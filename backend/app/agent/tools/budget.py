from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.agent.tools.registry import ToolContext, ToolResult, register_tool
from app.services.geo import normalize_city

TierName = Literal["economy", "comfort", "premium"]

_PER_DAY: dict[str, int] = {"economy": 320, "comfort": 620, "premium": 1150}

_PARTS: dict[str, list[tuple[str, int]]] = {
    "economy": [("交通", 34), ("住宿", 26), ("餐饮", 22), ("门票", 12), ("其他", 6)],
    "comfort": [("交通", 30), ("住宿", 30), ("餐饮", 22), ("门票", 12), ("其他", 6)],
    "premium": [("交通", 28), ("住宿", 34), ("餐饮", 22), ("门票", 10), ("其他", 6)],
}

_CITY_FACTOR: dict[str, float] = {
    "北京": 1.2, "上海": 1.2, "三亚": 1.25, "香港": 1.35, "澳门": 1.3, "台北": 1.15,
    "深圳": 1.2, "杭州": 1.05, "广州": 1.05, "厦门": 1.05, "青岛": 1.0, "成都": 1.0,
    "重庆": 0.95, "西安": 0.95, "长沙": 0.9, "武汉": 0.95, "南京": 1.0, "苏州": 1.0,
}

TIER_LABEL = {"economy": "经济", "comfort": "舒适", "premium": "品质"}


def city_factor(city: str | None) -> float:
    if not city:
        return 1.0
    return _CITY_FACTOR.get(normalize_city(city) or city, 0.9)


def estimate_budget(
    days: int,
    people: int,
    tier: str = "comfort",
    city: str | None = None,
    include_hotel: bool = True,
) -> dict:
    tier = tier if tier in _PER_DAY else "comfort"
    days = max(1, min(days, 30))
    people = max(1, min(people, 20))
    factor = city_factor(city) * (1.0 if include_hotel else 0.74)
    per_person_per_day = int(round(_PER_DAY[tier] * factor / 10) * 10)
    mid = per_person_per_day * days * people
    total_low = int(round(mid * 0.9 / 100) * 100)
    total_high = int(round(mid * 1.15 / 100) * 100)

    parts = [{"k": name, "v": percent, "c": f"k{idx + 1}"} for idx, (name, percent) in enumerate(_PARTS[tier])]
    breakdown = {name: int(round(mid * percent / 100 / 50) * 50) for name, percent in _PARTS[tier]}

    return {
        "tier": tier,
        "tier_label": TIER_LABEL[tier],
        "per_person_per_day": per_person_per_day,
        "total_low": total_low,
        "total_high": total_high,
        "total_label": f"¥{total_low:,}–{total_high:,}",
        "parts": parts,
        "breakdown": breakdown,
        "budget": {
            "people": f"{people} 人估算 · {'含住宿' if include_hotel else '不含住宿'}",
            "total": f"¥{total_low:,}–{total_high:,}",
            "parts": parts,
        },
        "note": f"按{TIER_LABEL[tier]}档、人均每日约 ¥{per_person_per_day} 估算，实际随季节浮动。",
    }


class BudgetArgs(BaseModel):
    days: int = Field(default=2, ge=1, le=30)
    people: int = Field(default=2, ge=1, le=20)
    tier: TierName = "comfort"
    city: str | None = None
    include_hotel: bool = True


@register_tool(
    name="budget.estimate",
    description="按天数、人数与预算档位估算旅行总花费与分项占比",
    args_model=BudgetArgs,
)
async def budget_estimate(args: BudgetArgs, ctx: ToolContext) -> ToolResult:
    data = estimate_budget(args.days, args.people, args.tier, args.city or ctx.city, args.include_hotel)
    return ToolResult(ok=True, data=data)