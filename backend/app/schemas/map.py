from pydantic import BaseModel, Field

from app.schemas.trip import MapPoint, TripCard


class MapRequest(BaseModel):
    city: str | None = None
    card: TripCard | None = None
    trip_id: str | None = None


class MapOut(BaseModel):
    city: str | None = None
    points: list[MapPoint] = Field(default_factory=list)
    center: dict[str, float] | None = None
    zoom: int = 12
    total: int = 0