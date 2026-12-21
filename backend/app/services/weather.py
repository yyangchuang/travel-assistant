"""天气服务：有和风天气 KEY 走真实接口，没有则用「城市+日期」为种子的确定性 mock。"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.geo import city_center, normalize_city

logger = get_logger(__name__)

_MONTH_BASE: dict[int, tuple[int, int]] = {
    1: (-2, 7), 2: (0, 10), 3: (5, 16), 4: (11, 22), 5: (16, 27), 6: (21, 31),
    7: (24, 34), 8: (23, 33), 9: (19, 28), 10: (13, 23), 11: (6, 16), 12: (0, 8),
}

_SEASON_CONDS: dict[str, list[str]] = {
    "spring": ["晴", "多云", "阴", "小雨"],
    "summer": ["晴", "多云", "阵雨", "雷阵雨"],
    "autumn": ["晴", "多云", "阴", "小雨"],
    "winter": ["晴", "多云", "阴", "小雪"],
}


def _season(month: int) -> str:
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    if month in (9, 10, 11):
        return "autumn"
    return "winter"


def _tip_for(cond: str, high: int, low: int) -> str:
    if "雨" in cond or "雷" in cond:
        return "记得带伞"
    if "雪" in cond:
        return "注意保暖防滑"
    if high >= 32:
        return "紫外线强，注意补水"
    if low <= 2:
        return "早晚较冷，多穿一件"
    if cond == "晴":
        return "适合户外"
    if cond == "阴":
        return "体感舒适"
    return "出行无碍"


def _mock_day(city: str, day: date) -> dict:
    seed = int(hashlib.md5(f"{city}:{day.isoformat()}".encode()).hexdigest()[:8], 16)
    low_base, high_base = _MONTH_BASE[day.month]
    lat, _ = city_center(city)
    latitude_shift = round((35 - lat) * 0.45)
    conds = _SEASON_CONDS[_season(day.month)]
    cond = conds[seed % len(conds)]
    high = high_base + latitude_shift + seed % 4 - 1
    low = min(low_base + latitude_shift + (seed >> 4) % 3 - 1, high - 3)
    if "雨" in cond:
        high -= 2
        low -= 1
    return {
        "date": day.isoformat(),
        "cond": cond,
        "temp_high": high,
        "temp_low": low,
        "temp": f"{low}° / {high}°",
        "tip": _tip_for(cond, high, low),
        "wind": ["微风", "东风 2 级", "北风 3 级"][seed % 3],
        "source": "mock",
    }


async def _fetch_qweather(city: str, days: int) -> list[dict] | None:
    settings = get_settings()
    if not settings.weather_api_key:
        return None
    lat, lng = city_center(city)
    params = {"location": f"{lng:.2f},{lat:.2f}", "key": settings.weather_api_key}
    # 新版和风天气要求使用专属 API Host
    base_url = (
        f"https://{settings.weather_api_host}/v7"
        if settings.weather_api_host
        else settings.weather_base_url
    )
    try:
        async with httpx.AsyncClient(timeout=settings.weather_timeout) as client:
            resp = await client.get(f"{base_url}/weather/7d", params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        logger.warning("qweather request failed, fallback to mock: %s", exc)
        return None

    daily = payload.get("daily") or []
    if not daily:
        return None
    result = []
    for row in daily[:days]:
        high = int(row.get("tempMax", 0))
        low = int(row.get("tempMin", 0))
        cond = row.get("textDay") or "多云"
        result.append(
            {
                "date": row.get("fxDate", ""),
                "cond": cond,
                "temp_high": high,
                "temp_low": low,
                "temp": f"{low}° / {high}°",
                "tip": _tip_for(cond, high, low),
                # 新版和风用 windDirDay，旧版为 windDir
                "wind": row.get("windDirDay") or row.get("windDir", ""),
                "source": "qweather",
            }
        )
    return result


async def get_forecast(city: str, start: date | None = None, days: int = 3) -> list[dict]:
    city = normalize_city(city) or city
    days = max(1, min(days, 7))
    start = start or date.today()
    real = await _fetch_qweather(city, days)
    if real:
        return real[:days]
    return [_mock_day(city, start + timedelta(days=offset)) for offset in range(days)]