import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cost import CostRecord
from app.models.forecast import Forecast, ForecastType
from app.services.forecast_models import ForecastResult, benchmark

logger = logging.getLogger(__name__)


class ForecastService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_forecasts(self, subscription_id: UUID) -> list[Forecast]:
        forecasts = []
        forecasts.append(await self._generate(subscription_id, ForecastType.MONTHLY))
        forecasts.append(await self._generate(subscription_id, ForecastType.QUARTERLY))
        forecasts.append(await self._generate(subscription_id, ForecastType.ANNUAL))
        return [f for f in forecasts if f is not None]

    async def get_latest(
        self, subscription_id: UUID | None, forecast_type: ForecastType
    ) -> Forecast | None:
        query = (
            select(Forecast)
            .where(Forecast.forecast_type == forecast_type)
            .order_by(Forecast.generated_at.desc())
            .limit(1)
        )
        if subscription_id:
            query = query.where(Forecast.subscription_id == subscription_id)

        return (await self.db.execute(query)).scalar_one_or_none()

    async def evaluate(self, subscription_id: UUID, horizon: int = 30) -> ForecastResult | None:
        end_date = date.today()
        start_date = end_date - timedelta(days=180)
        result = await self.db.execute(
            select(CostRecord.usage_date, func.sum(CostRecord.amount).label("total"))
            .where(CostRecord.subscription_id == subscription_id,
                   CostRecord.usage_date.between(start_date, end_date))
            .group_by(CostRecord.usage_date).order_by(CostRecord.usage_date)
        )
        observations = [(row.usage_date, float(row.total)) for row in result.all()]
        try:
            return benchmark(observations, horizon)
        except ValueError:
            return None

    async def _generate(
        self, subscription_id: UUID, forecast_type: ForecastType
    ) -> Forecast | None:
        end_date = date.today()
        start_date = end_date - timedelta(days=180)

        result = await self.db.execute(
            select(CostRecord.usage_date, func.sum(CostRecord.amount).label("total"))
            .where(
                CostRecord.subscription_id == subscription_id,
                CostRecord.usage_date.between(start_date, end_date),
            )
            .group_by(CostRecord.usage_date)
            .order_by(CostRecord.usage_date)
        )
        rows = result.all()

        if len(rows) < 28:
            logger.warning("Insufficient data for forecasting subscription %s", subscription_id)
            return None

        observations = [(r.usage_date, float(r.total)) for r in rows]

        today = date.today()
        if forecast_type == ForecastType.MONTHLY:
            period_start = today.replace(day=1) + timedelta(days=32)
            period_start = period_start.replace(day=1)
            period_end = (period_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        elif forecast_type == ForecastType.QUARTERLY:
            period_start = today
            period_end = today + timedelta(days=90)
        else:
            period_start = today
            period_end = today + timedelta(days=365)

        horizon = (period_end - period_start).days + 1
        try:
            result = benchmark(observations, horizon)
        except ValueError:
            logger.warning("Insufficient data for forecasting subscription %s", subscription_id)
            return None

        forecast = Forecast(
            subscription_id=subscription_id,
            forecast_type=forecast_type,
            period_start=period_start,
            period_end=period_end,
            predicted_cost=Decimal(str(round(result.predicted, 2))),
            lower_bound=Decimal(str(round(result.lower, 2))),
            upper_bound=Decimal(str(round(result.upper, 2))),
            confidence_level=Decimal("95.0"),
            model_used=result.model,
        )
        self.db.add(forecast)
        await self.db.flush()
        return forecast
