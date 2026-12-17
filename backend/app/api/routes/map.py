from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools.mapdata import center_of, points_from_card
from app.api.deps import optional_session, parse_uuid
from app.models import Trip
from app.schemas.map import MapOut, MapRequest
from app.schemas.trip import MapPoint
from app.services.geo import normalize_city, pois_for_city

router = APIRouter(prefix="/map", tags=["map"])


def _build(city: str | None, card: dict | None) -> MapOut:
    points = points_from_card(card)
    if not points and city:
        points = [
            {"name": poi.name, "lat": poi.lat, "lng": poi.lng, "day": 1, "category": poi.category}
            for poi in pois_for_city(city)
        ]
    if not points:
        raise HTTPException(status_code=422, detail="至少提供 city / card / trip_id 之一")
    return MapOut(
        city=city,
        points=[MapPoint.model_validate(point) for point in points],
        center=center_of(points, city),
        total=len(points),
    )


@router.post("/points", response_model=MapOut)
async def map_points(
    payload: MapRequest,
    session: AsyncSession | None = Depends(optional_session),
) -> MapOut:
    city = normalize_city(payload.city)
    card = payload.card.model_dump() if payload.card else None

    if card is None and payload.trip_id:
        if session is None:
            raise HTTPException(status_code=503, detail="无库模式下请直接传 card")
        trip_id = parse_uuid(payload.trip_id, "trip_id")
        trip = await session.get(Trip, trip_id) if trip_id else None
        if trip is None:
            raise HTTPException(status_code=404, detail="行程不存在")
        card = trip.card
        city = city or normalize_city(trip.destination)

    return _build(city, card)


@router.get("/points", response_model=MapOut)
async def city_points(city: str = Query(..., description="城市名")) -> MapOut:
    normalized = normalize_city(city) or city
    return _build(normalized, None)