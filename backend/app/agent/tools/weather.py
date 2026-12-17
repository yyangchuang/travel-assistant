from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.agent.tools.registry import ToolContext, ToolResult, register_tool
from app.services.geo import normalize_city
from app.services.weather import get_forecast


class WeatherArgs(BaseModel):
    city: str | None = None
    start: str | None = Field(default=None, description="YYYY-MM-DD，缺省从今天开始")
    days: int = Field(default=3, ge=1, le=7)


@register_tool(
    name="weather.lookup",
    description="查询目的地未来几天的天气、气温与出行提示",
    args_model=WeatherArgs,
)
async def weather_lookup(args: WeatherArgs, ctx: ToolContext) -> ToolResult:
    city = normalize_city(args.city) or ctx.city
    if not city:
        return ToolResult(ok=False, error="缺少城市，无法查询天气")

    start = date.fromisoformat(args.start) if args.start else ctx.start_date
    days = await get_forecast(city, start, args.days)
    return ToolResult(ok=True, data={"city": city, "days": days})