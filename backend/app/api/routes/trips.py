from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools import ToolContext, run_tool
from app.api.deps import current_user_id, get_session, parse_uuid
from app.models import Trip
from app.schemas.trip import TripCard, TripCreate, TripListOut, TripOut, TripPatch
from app.services.geo import normalize_city
from app.services.trip_store import replace_days, save_trip_from_card

router = APIRouter(prefix="/trips", tags=["trips"])


def _trip_out(trip: Trip) -> TripOut:
    return TripOut(
        id=str(trip.id),
        title=trip.title,
        destination=trip.destination,
        days=trip.days,
        people=trip.people,
        budget_tier=trip.budget_tier,
        status=trip.status,
        start_date=trip.start_date.isoformat() if trip.start_date else None,
        card=TripCard.model_validate(trip.card) if trip.card else None,
        created_at=trip.created_at.isoformat() if trip.created_at else None,
    )


async def _owned_trip(session: AsyncSession, trip_id: str, user_id: uuid.UUID) -> Trip:
    uid = parse_uuid(trip_id, "trip_id")
    trip = await session.get(Trip, uid) if uid else None
    # 统一返回 404，避免暴露他人行程是否存在
    if trip is None or trip.user_id != user_id:
        raise HTTPException(status_code=404, detail="行程不存在")
    return trip


@router.post("", response_model=TripOut, status_code=201)
async def create_trip(
    payload: TripCreate,
    user_id: uuid.UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> TripOut:
    city = normalize_city(payload.destination)
    if not city:
        raise HTTPException(status_code=422, detail="目的地不能为空")

    start = date.fromisoformat(payload.start_date) if payload.start_date else None
    ctx = ToolContext(
        city=city,
        start_date=start,
        days=payload.days,
        people=payload.people,
        budget_tier=payload.budget_tier,
        prefs=payload.prefs,
    )
    result = await run_tool(
        "itinerary.build",
        {
            "city": city,
            "days": payload.days,
            "people": payload.people,
            "start": payload.start_date,
            "tier": payload.budget_tier,
            "themes": list(payload.prefs.get("themes") or ["人文"]),
        },
        ctx,
    )
    if not result.ok:
        raise HTTPException(status_code=400, detail=result.error or "行程生成失败")

    card = result.data["card"]
    trip = await save_trip_from_card(
        session,
        card=card,
        conversation_id=parse_uuid(payload.conversation_id, "conversation_id"),
        user_id=user_id,
        people=payload.people,
        budget_tier=payload.budget_tier,
        prefs=payload.prefs,
        start_date=start,
    )
    if payload.title:
        trip.title = payload.title
        await session.flush()
    return _trip_out(trip)


@router.get("", response_model=TripListOut)
async def list_trips(
    user_id: uuid.UUID = Depends(current_user_id),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> TripListOut:
    filters = [Trip.user_id == user_id]

    total = (await session.execute(select(func.count()).select_from(Trip).where(*filters))).scalar_one()
    rows = (
        await session.execute(
            select(Trip).where(*filters).order_by(Trip.created_at.desc()).limit(limit).offset(offset)
        )
    ).scalars().all()
    return TripListOut(items=[_trip_out(trip) for trip in rows], total=int(total))


@router.get("/{trip_id}", response_model=TripOut)
async def get_trip(
    trip_id: str,
    user_id: uuid.UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> TripOut:
    trip = await _owned_trip(session, trip_id, user_id)
    return _trip_out(trip)


@router.patch("/{trip_id}", response_model=TripOut)
async def patch_trip(
    trip_id: str,
    payload: TripPatch,
    user_id: uuid.UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> TripOut:
    trip = await _owned_trip(session, trip_id, user_id)

    if payload.title is not None:
        trip.title = payload.title
    if payload.status is not None:
        trip.status = payload.status
    if payload.prefs is not None:
        trip.prefs = payload.prefs
    if payload.card is not None:
        card = payload.card.model_dump()
        trip.card = card
        trip.days = max(len(card.get("days") or []), 1)
        await replace_days(session, trip, card)

    await session.flush()
    return _trip_out(trip)


@router.delete("/{trip_id}", status_code=204)
async def delete_trip(
    trip_id: str,
    user_id: uuid.UUID = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
) -> None:
    trip = await _owned_trip(session, trip_id, user_id)
    await session.delete(trip)