import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RecommendationType(str, enum.Enum):
    RESIZE_VM = "resize_vm"
    STOP_VM = "stop_vm"
    DELETE_STORAGE = "delete_storage"
    DELETE_DISK = "delete_disk"
    RIGHTSIZE_DB = "rightsize_db"


class RecommendationStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"
    IMPLEMENTED = "implemented"


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resource_inventory.id"), nullable=False, index=True
    )
    recommendation_type: Mapped[RecommendationType] = mapped_column(Enum(RecommendationType), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    current_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    recommended_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    monthly_savings: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    annual_savings: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("85.0"))
    status: Mapped[RecommendationStatus] = mapped_column(
        Enum(RecommendationStatus), default=RecommendationStatus.PENDING
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
