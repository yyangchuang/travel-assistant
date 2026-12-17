from pydantic import BaseModel, Field


class WeatherDay(BaseModel):
    date: str
    cond: str
    temp_high: int
    temp_low: int
    temp: str
    tip: str
    wind: str | None = None
    source: str = "mock"


class WeatherOut(BaseModel):
    city: str
    days: list[WeatherDay] = Field(default_factory=list)
    source: str = "mock"
    updated_at: str | None = None