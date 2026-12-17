from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Trip, TripDay


async def save_trip_from_card(
    session: AsyncSession,
    *,
    card: dict[str, Any],
    conversation_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    people: int = 2,
    budget_tier: str = "comfort",
    prefs: dict[str, Any] | None = None,
    start_date=None,
) -> Trip:
    city = (card.get("title") or "").split(" · ")[0] or "未知"
    trip: Trip | None = None

    if conversation_id is not None:
        result = await session.execute(
            select(Trip).where(Trip.conversation_id == conversation_id).order_by(Trip.created_at.desc())
        )
        trip = result.scalars().first()

    if trip is None:
        trip = Trip(destination=city, title=card.get("title") or f"{city} 行程")
        session.add(trip)

    trip.conversation_id = conversation_id
    if user_id is not None:
        trip.user_id = user_id
    trip.destination = city
    trip.title = card.get("title") or trip.title
    trip.days = max(len(card.get("days") or []), 1)
    trip.people = people
    trip.budget_tier = budget_tier
    trip.start_date = start_date
    trip.prefs = prefs or {}
    trip.card = card
    await session.flush()

    await replace_days(session, trip, card)
    return trip


async def replace_days(session: AsyncSession, trip: Trip, card: dict[str, Any]) -> None:
    await session.execute(delete(TripDay).where(TripDay.trip_id == trip.id))
    for index, day in enumerate(card.get("days") or []):
        session.add(
            TripDay(
                trip_id=trip.id,
                day_index=index,
                label=day.get("label") or f"D{index + 1}",
                date_label=day.get("date"),
                weather={"cond": day.get("cond"), "temp": day.get("temp"), "tip": day.get("tip")},
                items=day.get("items") or [],
            )
        )
    await session.flush()