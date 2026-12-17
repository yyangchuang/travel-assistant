from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.agent.tools.registry import ToolContext, ToolResult, register_tool
from app.services.geo import city_center, find_poi, normalize_city, pois_for_city


def points_from_card(card: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not card:
        return []
    if card.get("points"):
        return list(card["points"])
    points: list[dict[str, Any]] = []
    for index, day in enumerate(card.get("days") or []):
        for item in day.get("items") or []:
            poi = find_poi(card.get("title", "").split(" ")[0], item.get("name", ""))
            if poi:
                points.append(
                    {
                        "name": poi.name,
                        "lat": poi.lat,
                        "lng": poi.lng,
                        "day": index + 1,
                        "category": poi.category,
                    }
                )
    return points


def center_of(points: list[dict[str, Any]], fallback_city: str | None = None) -> dict[str, float]:
    if points:
        return {
            "lat": round(sum(p["lat"] for p in points) / len(points), 4),
            "lng": round(sum(p["lng"] for p in points) / len(points), 4),
        }
    if fallback_city:
        lat, lng = city_center(fallback_city)
        return {"lat": lat, "lng": lng}
    return {"lat": 35.0, "lng": 105.0}


class MapArgs(BaseModel):
    city: str | None = None
    names: list[str] = Field(default_factory=list)
    card: dict[str, Any] | None = None


@register_tool(
    name="mapdata.points",
    description="把行程或景点名转换成带经纬度的地图点，供小程序地图页渲染",
    args_model=MapArgs,
)
async def map_points(args: MapArgs, ctx: ToolContext) -> ToolResult:
    city = normalize_city(args.city) or ctx.city
    card = args.card or ctx.draft
    points = points_from_card(card)

    if not points and args.names and city:
        for name in args.names:
            poi = find_poi(city, name)
            if poi:
                points.append(
                    {"name": poi.name, "lat": poi.lat, "lng": poi.lng, "day": 1, "category": poi.category}
                )
    if not points and city:
        points = [
            {"name": poi.name, "lat": poi.lat, "lng": poi.lng, "day": 1, "category": poi.category}
            for poi in pois_for_city(city)
        ]

    return ToolResult(
        ok=True,
        data={
            "city": city,
            "points": points,
            "center": center_of(points, city),
            "total": len(points),
        },
    )