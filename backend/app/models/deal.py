import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Deal(Base):
    __tablename__ = "deals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    listing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_market_value: Mapped[float | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    price_gap_percent: Mapped[float | None] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    signals: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    alerted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alerted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    listing: Mapped["Listing"] = relationship(back_populates="deals")
    alert_logs: Mapped[list["AlertLog"]] = relationship(back_populates="deal")

    __table_args__ = (
        Index("ix_deals_score", "score"),
        Index("ix_deals_created_at", "created_at"),
    )
