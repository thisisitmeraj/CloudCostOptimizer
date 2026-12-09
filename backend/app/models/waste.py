import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class WasteFindingType(str, enum.Enum):
    IDLE_VM = "idle_vm"
    UNDERUTILIZED = "underutilized"
    UNUSED_STORAGE = "unused_storage"
    ORPHANED_IP = "orphaned_ip"
    UNATTACHED_DISK = "unattached_disk"


class WasteSeverity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class WasteStatus(str, enum.Enum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class WasteFinding(Base):
    __tablename__ = "waste_findings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resource_inventory.id"), nullable=False, index=True
    )
    finding_type: Mapped[WasteFindingType] = mapped_column(Enum(WasteFindingType), nullable=False)
    severity: Mapped[WasteSeverity] = mapped_column(Enum(WasteSeverity), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_monthly_savings: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    evidence: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[WasteStatus] = mapped_column(Enum(WasteStatus), default=WasteStatus.OPEN)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
