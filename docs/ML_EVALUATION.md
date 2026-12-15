# M4 offline intelligence evaluation

This checkpoint uses generated costs only. It does not measure accuracy on a live Azure subscription. The fixture seed and generation code are in `backend/scripts/benchmark_forecasts.py` and `backend/scripts/generate_synthetic_costs.py`.

## Forecasting

The seed-42, 140-day series contains trend, weekly seasonality, noise, two spikes, missing dates, and a spending shift. Five rolling-origin folds score only observed validation dates. Training fills a missing day from the last preceding observation. Selection minimizes MAE, then RMSE. WAPE is omitted when its denominator is zero.

| Model | MAE | RMSE | WAPE |
| --- | ---: | ---: | ---: |
| Naive | 24.29 | 31.30 | 12.87% |
| Seasonal naive | 9.40 | 20.35 | 4.98% |
| Linear regression | 12.25 | 21.36 | 6.49% |
| Gradient boosting | 11.85 | 20.81 | 6.28% |

Seasonal naive was selected. Its 30-day total was 5569.06, with an empirical error-based interval of [5387.21, 5750.90]. The interval uses the 95th percentile of held-out weekly absolute total errors, scaled for the requested horizon; coverage has not been calibrated on live data. At least 28 observed days spanning 35 calendar days are required. Holt-Winters and Prophet were not added to the runtime benchmark because the lightweight image lacks those dependencies.

## Anomalies

The seed-17, 180-day fixture labels three spikes and the first 14 days of a spending shift, with three missing observations. Both methods use earlier observations for each evaluated day. The API uses MAD; Isolation Forest is a benchmark comparator.

| Detector | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| MAD | 0.571 | 0.471 | 0.516 |
| Isolation Forest | 0.438 | 0.412 | 0.424 |

The anomaly response includes severity, observed amount, prior median, deviation, explanation, and source. These labels are synthetic and do not establish live alert quality.

## Attribution and isolation

Attribution compares the last seven days with the preceding seven days by service and resource. Each amount is an observed cost-record delta; the API does not infer a root cause, utilization, or savings. Mixed currencies are rejected. Forecast and intelligence queries filter by subscription, and their routes use the shared ownership guard. Demo versus Azure provenance comes from the reserved demo subscription identifier.
