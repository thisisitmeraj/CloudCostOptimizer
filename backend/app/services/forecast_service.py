import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cost import CostRecord
from app.models.forecast import Forecast, ForecastType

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

        if len(rows) < 14:
            logger.warning("Insufficient data for forecasting subscription %s", subscription_id)
            return None

        df = pd.DataFrame([{"ds": r.usage_date, "y": float(r.total)} for r in rows])

        df["ds"] = pd.to_datetime(df["ds"])
        predicted, lower, upper, model = self._predict(df, forecast_type)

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

        forecast = Forecast(
            subscription_id=subscription_id,
            forecast_type=forecast_type,
            period_start=period_start,
            period_end=period_end,
            predicted_cost=Decimal(str(round(predicted, 2))),
            lower_bound=Decimal(str(round(lower, 2))),
            upper_bound=Decimal(str(round(upper, 2))),
            confidence_level=Decimal("95.0"),
            model_used=model,
        )
        self.db.add(forecast)
        await self.db.flush()
        return forecast

    def _predict(
        self, df: pd.DataFrame, forecast_type: ForecastType
    ) -> tuple[float, float, float, str]:
        periods = {"monthly": 30, "quarterly": 90, "annual": 365}
        horizon = periods[forecast_type.value]

        try:
            from prophet import Prophet

            model = Prophet(
                yearly_seasonality=True,
                weekly_seasonality=True,
                daily_seasonality=False,
                interval_width=0.95,
            )
            model.fit(df)
            future = model.make_future_dataframe(periods=horizon)
            forecast_df = model.predict(future)
            future_rows = forecast_df.tail(horizon)

            predicted = future_rows["yhat"].sum()
            lower = future_rows["yhat_lower"].sum()
            upper = future_rows["yhat_upper"].sum()
            return predicted, lower, upper, "prophet"
        except Exception as e:
            logger.warning("Prophet failed, falling back to sklearn: %s", e)
            return self._sklearn_predict(df, horizon)

    def _sklearn_predict(
        self, df: pd.DataFrame, horizon: int
    ) -> tuple[float, float, float, str]:
        from sklearn.linear_model import LinearRegression

        df = df.copy()
        df["day_num"] = (df["ds"] - df["ds"].min()).dt.days
        X = df[["day_num"]].values
        y = df["y"].values

        model = LinearRegression()
        model.fit(X, y)

        last_day = df["day_num"].max()
        future_days = np.arange(last_day + 1, last_day + horizon + 1).reshape(-1, 1)
        predictions = model.predict(future_days)

        predicted = float(predictions.sum())
        std = float(np.std(predictions))
        lower = predicted - 1.96 * std
        upper = predicted + 1.96 * std

        return predicted, max(lower, 0), upper, "sklearn_linear"
