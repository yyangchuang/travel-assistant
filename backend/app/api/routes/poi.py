from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.schemas.poi import Poi, PoiListOut
from app.services.geo import POIS, normalize_city, search_pois

router = APIRouter(prefix="/poi", tags=["poi"])


@router.get("/search", response_model=PoiListOut)
async def search_poi(
    city: str = Query(..., description="城市名，如 成都"),
    q: str | None = Query(default=None, description="关键词"),
    category: str | None = Query(default=None, description="人文/自然/美食/购物"),
    limit: int = Query(default=20, ge=1, le=50),
) -> PoiListOut:
    normalized = normalize_city(city) or city
    items = search_pois(normalized, q, category)[:limit]
    return PoiListOut(
        city=normalized,
        items=[Poi.model_validate(poi.as_dict()) for poi in items],
        total=len(items),
    )


@router.get("/{poi_id}", response_model=Poi)
async def get_poi(poi_id: str) -> Poi:
    for pois in POIS.values():
        for poi in pois:
            if poi.id == poi_id:
                return Poi.model_validate(poi.as_dict())
    raise HTTPException(status_code=404, detail="POI 不存在")