import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AlertChannel(str, enum.Enum):
    telegram = "telegram"
    discord = "discord"
    email = "email"


class AlertStatus(str, enum.Enum):
    sent = "sent"
    failed = "failed"


class AlertLog(Base):
    __tablename__ = "alert_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    deal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("deals.id", ondelete="CASCADE"), nullable=False
    )
    channel: Mapped[str] = mapped_column(
        Enum(AlertChannel, name="alert_channel_enum"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Enum(AlertStatus, name="alert_status_enum"), nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    deal: Mapped["Deal"] = relationship(back_populates="alert_logs")
