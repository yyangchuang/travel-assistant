from __future__ import annotations

import copy
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agent.tools.budget import estimate_budget
from app.agent.tools.registry import ToolContext, ToolResult, register_tool
from app.services.geo import PoiSeed, city_center, normalize_city, pois_for_city
from app.services.weather import get_forecast

TierName = Literal["economy", "comfort", "premium"]

_WEEKDAYS = ("一", "二", "三", "四", "五", "六", "日")
_TONES = ("blue", "green", "amber")
_NEAR_SLOTS = ("09:30", "14:00", "18:30")
_DAYTRIP_SLOTS = ("08:30", "18:30")
_DAY_TRIP_DEGREES = 0.22  # 距市中心约 25km 以上按「郊区一日游」处理


def _cn_num(value: int) -> str:
    table = "零一二三四五六七八九十"
    if 1 <= value <= 10:
        return table[value]
    return str(value)


def _theme_label(themes: list[str] | None) -> str:
    return themes[0] if themes else "经典"


def _weekday_label(day: date) -> str:
    return f"周{_WEEKDAYS[day.weekday()]}"


def _as_poi_dict(raw: PoiSeed | dict[str, Any]) -> dict[str, Any]:
    if isinstance(raw, PoiSeed):
        return raw.as_dict()
    return dict(raw)


def _order_by_area(pois: list[dict[str, Any]], themes: list[str] | None) -> list[dict[str, Any]]:
    """按片区聚类，减少折返；片区内按主题偏好排序。"""
    themes = themes or []

    def theme_score(poi: dict[str, Any]) -> int:
        return 2 if poi.get("category") in themes else 0

    areas: dict[str, list[dict[str, Any]]] = {}
    for poi in pois:
        areas.setdefault(poi.get("area") or "市区", []).append(poi)

    ordered: list[dict[str, Any]] = []
    for area in sorted(areas, key=lambda name: (-len(areas[name]), name)):
        group = sorted(areas[area], key=lambda poi: (-theme_score(poi), poi.get("name", "")))
        ordered.extend(group)
    return ordered


def _split_daytrips(pois: list[dict[str, Any]], city: str) -> tuple[list[dict], list[dict]]:
    center_lat, center_lng = city_center(city)
    near: list[dict[str, Any]] = []
    far: list[dict[str, Any]] = []
    for poi in pois:
        dist = max(abs(poi.get("lat", 0) - center_lat), abs(poi.get("lng", 0) - center_lng))
        (far if dist > _DAY_TRIP_DEGREES else near).append(poi)
    return near, far


def _take(cursor: int, pool: list[dict[str, Any]], need: int, used: set[str]) -> tuple[list[dict], int]:
    picked: list[dict[str, Any]] = []
    attempts = 0
    while len(picked) < need and attempts < len(pool) * 2 and pool:
        poi = pool[cursor % len(pool)]
        cursor += 1
        attempts += 1
        if poi.get("name") in used:
            continue
        used.add(poi["name"])
        picked.append(poi)
    return picked, cursor


def build_card(
    city: str,
    start: date,
    days: int,
    people: int,
    tier: str,
    themes: list[str] | None,
    weather: list[dict[str, Any]] | None,
    candidates: list[PoiSeed | dict[str, Any]] | None,
) -> dict[str, Any]:
    days = max(1, min(days, 15))
    people = max(1, min(people, 20))
    themes = themes or ["人文"]
    pois = [_as_poi_dict(item) for item in (candidates or pois_for_city(city))]
    near, far = _split_daytrips(pois, city)
    ordered_near = _order_by_area(near, themes)

    cursor = 0
    used: set[str] = set()
    day_pois: list[list[dict[str, Any]]] = []
    for index in range(days):
        bucket: list[dict[str, Any]] = []
        if far and index % 2 == 0:
            trip = far.pop(0)
            bucket.append(trip)
            used.add(trip["name"])
            need = 1
        else:
            need = 3
        picked, cursor = _take(cursor, ordered_near, need, used)
        if len(picked) < need:
            # 小城市 POI 池不够时允许重复，保证每天都有安排
            extra, cursor = _take(cursor, ordered_near, need - len(picked), set())
            picked.extend(extra)
        bucket.extend(picked)
        if not bucket:
            bucket = pois[:1]
        day_pois.append(bucket)

    weather = weather or []
    card_days = []
    points = []
    for index, bucket in enumerate(day_pois):
        current = start + timedelta(days=index)
        forecast = weather[index] if index < len(weather) else {}
        slots = _DAYTRIP_SLOTS if len(bucket) == 2 else _NEAR_SLOTS
        items = []
        for item_index, poi in enumerate(bucket):
            items.append(
                {
                    "no": item_index + 1,
                    "time": slots[min(item_index, len(slots) - 1)],
                    "name": poi.get("name", ""),
                    "desc": poi.get("desc", ""),
                    "tone": _TONES[item_index % len(_TONES)],
                }
            )
            points.append(
                {
                    "name": poi.get("name", ""),
                    "lat": poi.get("lat", 0.0),
                    "lng": poi.get("lng", 0.0),
                    "day": index + 1,
                    "category": poi.get("category"),
                }
            )
        card_days.append(
            {
                "label": f"D{index + 1}",
                "date": f"{current.month}/{current.day} {_weekday_label(current)}",
                "cond": forecast.get("cond", "多云"),
                "temp": forecast.get("temp", "18° / 26°"),
                "tip": forecast.get("tip", "出行无碍"),
                "items": items,
            }
        )

    budget = estimate_budget(days, people, tier, city)
    end = start + timedelta(days=days - 1)
    nights = max(days - 1, 0)
    sub_parts = [f"{start.month}/{start.day} – {end.month}/{end.day}", f"{days} 天"]
    if nights:
        sub_parts.append(f"{nights} 晚")
    sub_parts.append(f"{people} 人")

    return {
        "title": f"{city} · {_theme_label(themes)}{_cn_num(days)}日",
        "sub": " · ".join(sub_parts),
        "days": card_days,
        "budget": budget["budget"],
        "points": points,
    }


class ItineraryArgs(BaseModel):
    city: str | None = None
    days: int = Field(default=2, ge=1, le=15)
    people: int = Field(default=2, ge=1, le=20)
    start: str | None = None
    tier: TierName = "comfort"
    themes: list[str] = Field(default_factory=list)
    weather: list[dict[str, Any]] | None = None
    candidates: list[dict[str, Any]] | None = None


@register_tool(
    name="itinerary.build",
    description="把城市、天数、偏好与天气组合成结构化行程卡片（含每日安排与预算）",
    args_model=ItineraryArgs,
)
async def itinerary_build(args: ItineraryArgs, ctx: ToolContext) -> ToolResult:
    city = normalize_city(args.city) or ctx.city
    if not city:
        return ToolResult(ok=False, error="缺少目的地城市，无法生成行程")

    start = date.fromisoformat(args.start) if args.start else (ctx.start_date or date.today())
    weather = args.weather
    if not weather:
        weather = await get_forecast(city, start, args.days)

    card = build_card(
        city=city,
        start=start,
        days=args.days,
        people=args.people,
        tier=args.tier,
        themes=args.themes or ["人文"],
        weather=weather,
        candidates=args.candidates,
    )
    return ToolResult(ok=True, data={"city": city, "card": card})


def adjust_card(
    card: dict[str, Any],
    city: str,
    day: int | None = None,
    theme: str | None = None,
    less_walk: bool = False,
    candidates: list[PoiSeed | dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """只改动目标天内的时间线，其余天保持原样（对齐「改一处不推倒重来」）。"""
    updated = copy.deepcopy(card)
    days = updated.get("days") or []
    if not days:
        return updated, []

    pool = [_as_poi_dict(item) for item in (candidates or pois_for_city(city))]
    used = {item["name"] for d in days for item in d.get("items", [])}
    targets = [day - 1] if day and 1 <= day <= len(days) else list(range(len(days)))
    changed: list[str] = []

    for index in targets:
        current = days[index]
        items = current.get("items") or []
        if less_walk and len(items) > 2:
            items = items[:2]
            current["tip"] = "今日步行较少"
        if theme:
            replacements = [poi for poi in pool if poi.get("category") == theme and poi["name"] not in used]
            for slot in range(min(2, len(items))):
                if slot < len(replacements):
                    poi = replacements[slot]
                    used.add(poi["name"])
                    items[slot] = {
                        "no": slot + 1,
                        "time": items[slot].get("time", _NEAR_SLOTS[slot]),
                        "name": poi["name"],
                        "desc": poi.get("desc", ""),
                        "tone": items[slot].get("tone", _TONES[slot % len(_TONES)]),
                    }
        for order, item in enumerate(items):
            item["no"] = order + 1
        current["items"] = items
        changed.append(current.get("label", f"D{index + 1}"))

    return updated, changed


class AdjustArgs(BaseModel):
    city: str | None = None
    card: dict[str, Any] | None = None
    day: int | None = Field(default=None, ge=1, le=15)
    theme: str | None = None
    less_walk: bool = False
    candidates: list[dict[str, Any]] | None = None


@register_tool(
    name="itinerary.adjust",
    description="对已有行程做局部调整：换主题、减少步行、只改指定某一天",
    args_model=AdjustArgs,
)
async def itinerary_adjust(args: AdjustArgs, ctx: ToolContext) -> ToolResult:
    card = args.card or ctx.draft
    if not card:
        return ToolResult(ok=False, error="没有可调整的行程，请先生成一份行程")
    city = normalize_city(args.city) or ctx.city or "成都"
    updated, changed = adjust_card(card, city, args.day, args.theme, args.less_walk, args.candidates)
    return ToolResult(ok=True, data={"city": city, "card": updated, "changed_days": changed})