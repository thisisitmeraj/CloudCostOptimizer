# M5 offline FinOps contracts

All estimates are read-only and use stored subscription costs or explicit scenario assumptions. No cloud resource is modified. The demo subscription remains synthetic; live Azure savings and anomaly quality are unverified.

## Evidence and estimates

Waste evidence is `confirmed` only when inventory explicitly reports a resource unattached. Low measured utilization over at least seven days is `suspected`. Missing or shorter telemetry is `insufficient_evidence`. Legacy waste findings now avoid presenting a single observation or stale inventory as confirmed inactivity, and they no longer invent a disk cost when one is missing.

The what-if simulator reads the inventory monthly cost. Shutdown and removal assume full cost reduction; resizing and scheduling use an explicitly supplied fraction. Conservative, expected and optimistic figures apply 50% of confidence-adjusted savings, confidence-adjusted savings and gross savings respectively. Ranking discounts expected savings for operational risk and effort, explains that discount, and retains one scenario per resource so alternatives do not add overlapping savings. These are estimates, not verified savings.

## Budgets and actions

Budget outlook combines spend in the current budget period with the existing forecast's expected and interval totals. It labels a breach likely when the lower estimate exceeds the budget, possible when only the upper estimate does, and insufficient when no usable forecast exists. A budget already exceeded is reported without requiring a forecast.

Optimization actions progress through proposed, approved, implemented and verified states. The API records state only; it never remediates a cloud resource. Verification requires complete observed daily costs for equivalent 30-day periods before and after implementation, then records their difference separately from the proposal. This is the initial contract for M6 approval and audit workflows.

## Anomaly benchmark

The seasonal residual detector was calibrated on synthetic seed 17 and evaluated on held-out synthetic seed 29. Its threshold was selected on calibration data only. On evaluation data, it reached precision 0.593, recall 1.000 and F1 0.744, compared with MAD F1 0.563 on the same dataset and the M4 baseline F1 0.516. The API now uses the seasonal method. These results do not establish live Azure accuracy.
