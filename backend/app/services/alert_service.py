import logging
import smtplib
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from email.mime.text import MIMEText
from uuid import UUID

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.alert import Alert, AlertSeverity, AlertType
from app.models.budget import Budget
from app.models.cost import CostRecord

logger = logging.getLogger(__name__)
settings = get_settings()


class AlertService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def check_budgets(self) -> list[Alert]:
        alerts = []
        budgets = (await self.db.execute(select(Budget))).scalars().all()

        for budget in budgets:
            current_spend = await self._get_period_spend(budget)
            utilization = (current_spend / budget.amount * 100) if budget.amount > 0 else Decimal("0")

            if budget.alert_threshold_90 and utilization >= 90:
                alert = await self._create_alert(
                    budget, AlertType.BUDGET_90, AlertSeverity.CRITICAL,
                    f"Budget '{budget.name}' at {utilization:.1f}%",
                    f"Current spend ${current_spend:.2f} of ${budget.amount:.2f} budget (90% threshold exceeded).",
                )
                if alert:
                    alerts.append(alert)
            elif budget.alert_threshold_80 and utilization >= 80:
                alert = await self._create_alert(
                    budget, AlertType.BUDGET_80, AlertSeverity.WARNING,
                    f"Budget '{budget.name}' at {utilization:.1f}%",
                    f"Current spend ${current_spend:.2f} of ${budget.amount:.2f} budget (80% threshold exceeded).",
                )
                if alert:
                    alerts.append(alert)

        return alerts

    async def detect_cost_spikes(self, subscription_id: UUID) -> Alert | None:
        today = date.today()
        week_ago = today - timedelta(days=7)
        two_weeks_ago = today - timedelta(days=14)

        current = await self._sum_costs(subscription_id, week_ago, today)
        previous = await self._sum_costs(subscription_id, two_weeks_ago, week_ago)

        if previous > 0 and current > previous * Decimal("1.5"):
            increase = ((current - previous) / previous * 100).quantize(Decimal("0.1"))
            alert = Alert(
                subscription_id=subscription_id,
                alert_type=AlertType.COST_SPIKE,
                severity=AlertSeverity.WARNING,
                title="Cost spike detected",
                message=f"Weekly costs increased by {increase}% (${previous:.2f} → ${current:.2f}).",
            )
            self.db.add(alert)
            await self.db.flush()
            await self._notify(alert)
            return alert
        return None

    async def get_alerts(
        self, subscription_id: UUID | None = None, acknowledged: bool | None = None,
        page: int = 1, page_size: int = 20,
    ) -> tuple[list[Alert], int]:
        query = select(Alert)
        count_query = select(func.count()).select_from(Alert)

        if subscription_id:
            query = query.where(Alert.subscription_id == subscription_id)
            count_query = count_query.where(Alert.subscription_id == subscription_id)
        if acknowledged is not None:
            query = query.where(Alert.is_acknowledged == acknowledged)
            count_query = count_query.where(Alert.is_acknowledged == acknowledged)

        total = (await self.db.execute(count_query)).scalar() or 0
        result = await self.db.execute(
            query.order_by(Alert.triggered_at.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.scalars().all()), total

    async def acknowledge(self, alert_id: UUID) -> Alert | None:
        alert = await self.db.get(Alert, alert_id)
        if alert:
            alert.is_acknowledged = True
            await self.db.flush()
        return alert

    async def create_budget(self, data: dict) -> Budget:
        budget = Budget(**data)
        self.db.add(budget)
        await self.db.flush()
        return budget

    async def get_budgets(self, subscription_id: UUID | None = None) -> list[Budget]:
        query = select(Budget)
        if subscription_id:
            query = query.where(Budget.subscription_id == subscription_id)
        return list((await self.db.execute(query)).scalars().all())

    async def _create_alert(
        self, budget: Budget, alert_type: AlertType, severity: AlertSeverity,
        title: str, message: str,
    ) -> Alert | None:
        today = datetime.now(timezone.utc).date()
        existing = await self.db.execute(
            select(Alert).where(
                Alert.budget_id == budget.id,
                Alert.alert_type == alert_type,
                func.date(Alert.triggered_at) == today,
            )
        )
        if existing.scalar_one_or_none():
            return None

        alert = Alert(
            subscription_id=budget.subscription_id,
            budget_id=budget.id,
            alert_type=alert_type,
            severity=severity,
            title=title,
            message=message,
        )
        self.db.add(alert)
        await self.db.flush()
        await self._notify(alert)
        return alert

    async def _get_period_spend(self, budget: Budget) -> Decimal:
        today = date.today()
        if budget.period.value == "monthly":
            start = today.replace(day=1)
        elif budget.period.value == "quarterly":
            quarter_month = ((today.month - 1) // 3) * 3 + 1
            start = today.replace(month=quarter_month, day=1)
        else:
            start = today.replace(month=1, day=1)

        return await self._sum_costs(budget.subscription_id, start, today)

    async def _sum_costs(self, subscription_id: UUID, start: date, end: date) -> Decimal:
        result = await self.db.execute(
            select(func.coalesce(func.sum(CostRecord.amount), 0)).where(
                CostRecord.subscription_id == subscription_id,
                CostRecord.usage_date.between(start, end),
            )
        )
        return Decimal(str(result.scalar() or 0))

    async def _notify(self, alert: Alert) -> None:
        if settings.SMTP_HOST:
            try:
                msg = MIMEText(alert.message)
                msg["Subject"] = f"[Cost Optimizer] {alert.title}"
                msg["From"] = settings.SMTP_FROM
                msg["To"] = settings.SMTP_USER

                with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
                    server.starttls()
                    if settings.SMTP_USER and settings.SMTP_PASSWORD:
                        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                    server.send_message(msg)
                alert.notified_email = True
            except Exception as e:
                logger.error("Failed to send email alert: %s", e)

        if settings.TEAMS_WEBHOOK_URL:
            try:
                async with httpx.AsyncClient() as client:
                    await client.post(settings.TEAMS_WEBHOOK_URL, json={
                        "@type": "MessageCard",
                        "summary": alert.title,
                        "themeColor": "FF0000" if alert.severity == AlertSeverity.CRITICAL else "FFA500",
                        "title": alert.title,
                        "text": alert.message,
                    })
                alert.notified_teams = True
            except Exception as e:
                logger.error("Failed to send Teams alert: %s", e)
