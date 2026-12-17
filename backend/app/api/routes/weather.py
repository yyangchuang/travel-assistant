from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.schemas.weather import WeatherDay, WeatherOut
from app.services.geo import normalize_city
from app.services.weather import get_forecast

router = APIRouter(tags=["weather"])


@router.get("/weather", response_model=WeatherOut)
async def weather(
    city: str = Query(..., description="城市名"),
    start: str | None = Query(default=None, description="YYYY-MM-DD，默认今天"),
    days: int = Query(default=3, ge=1, le=7),
) -> WeatherOut:
    normalized = normalize_city(city) or city
    start_date: date | None = None
    if start:
        try:
            start_date = date.fromisoformat(start)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="start 需要 YYYY-MM-DD 格式") from exc

    rows = await get_forecast(normalized, start_date, days)
    return WeatherOut(
        city=normalized,
        days=[WeatherDay.model_validate(row) for row in rows],
        source=rows[0]["source"] if rows else "mock",
    )