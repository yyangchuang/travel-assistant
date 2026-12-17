import uuid
from datetime import date
from typing import Any

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKey


class Trip(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "trips"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(128))
    destination: Mapped[str] = mapped_column(String(64), index=True)
    start_date: Mapped[date | None] = mapped_column(Date)
    days: Mapped[int] = mapped_column(Integer, default=1)
    people: Mapped[int] = mapped_column(Integer, default=2)
    budget_tier: Mapped[str] = mapped_column(String(16), default="comfort")
    status: Mapped[str] = mapped_column(String(16), default="draft")
    prefs: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    card: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class TripDay(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "trip_days"

    trip_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), index=True
    )
    day_index: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(16))
    date_label: Mapped[str | None] = mapped_column(String(32))
    weather: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)