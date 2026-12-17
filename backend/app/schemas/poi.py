from pydantic import BaseModel, Field


class Poi(BaseModel):
    id: str
    name: str
    city: str
    category: str
    desc: str
    lat: float
    lng: float
    area: str | None = None
    ticket: int = 0
    duration_min: int = 90
    rating: float = 4.5
    tags: list[str] = Field(default_factory=list)


class PoiListOut(BaseModel):
    city: str
    items: list[Poi]
    total: int