import enum
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ForecastType(str, enum.Enum):
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"


class Forecast(Base):
    __tablename__ = "forecasts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subscription_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("azure_subscriptions.id"), nullable=False, index=True
    )
    forecast_type: Mapped[ForecastType] = mapped_column(Enum(ForecastType), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    predicted_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    lower_bound: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    upper_bound: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    confidence_level: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("95.0"))
    model_used: Mapped[str] = mapped_column(String(50), default="prophet")
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
