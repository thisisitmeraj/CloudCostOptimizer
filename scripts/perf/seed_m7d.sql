-- Run only against costoptimizer_e2e after seed_e2e_data.
-- 300 synthetic resources, 600 metrics and 27,000 additional daily costs.
WITH scopes(subscription_id, label, resource_count, monthly_cost) AS (
    VALUES
      ('10000000-0000-0000-0000-000000000001'::uuid, 'alpha', 200, 12.00::numeric),
      ('10000000-0000-0000-0000-000000000002'::uuid, 'beta', 50, 24.00::numeric),
      ('10000000-0000-0000-0000-000000000003'::uuid, 'foreign', 50, 36.00::numeric)
)
INSERT INTO resource_inventory
    (id, subscription_id, azure_resource_id, resource_name, resource_type,
     resource_group, monthly_cost, metadata, created_at)
SELECT gen_random_uuid(), scope.subscription_id,
       '/perf/' || scope.label || '/' || series.resource_number,
       'Synthetic resource ' || series.resource_number,
       'Microsoft.Compute/virtualMachines', 'rg-perf', scope.monthly_cost,
       '{}'::jsonb, now()
FROM scopes AS scope
CROSS JOIN LATERAL generate_series(1, scope.resource_count) AS series(resource_number);

INSERT INTO resource_metrics
    (id, resource_id, metric_name, metric_value, unit, collected_at, period_days)
SELECT gen_random_uuid(), resource.id, 'cpu_percent', sample.value, 'percent',
       now() - sample.age, 7
FROM resource_inventory AS resource
CROSS JOIN (VALUES (20.0::numeric, interval '1 day'),
                   (28.0::numeric, interval '2 days')) AS sample(value, age)
WHERE resource.azure_resource_id LIKE '/perf/%';

INSERT INTO cost_records
    (id, subscription_id, usage_date, service_name, resource_group, resource_id,
     resource_name, amount, currency, tags, created_at)
SELECT gen_random_uuid(), resource.subscription_id, current_date - day.days_ago,
       'Synthetic Compute', 'rg-perf', resource.azure_resource_id,
       resource.resource_name, resource.monthly_cost / 30, 'USD', '{}'::jsonb, now()
FROM resource_inventory AS resource
CROSS JOIN generate_series(0, 89) AS day(days_ago)
WHERE resource.azure_resource_id LIKE '/perf/%';

ANALYZE resource_inventory;
ANALYZE resource_metrics;
ANALYZE cost_records;
