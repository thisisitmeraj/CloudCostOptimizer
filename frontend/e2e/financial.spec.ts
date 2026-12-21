import { test, expect } from './fixtures/test';

test('overview and Cost Explorer show the selected subscription cost', async ({ page, login, subscriptions }) => {
  await login(page);
  await page.goto('/costs');
  const summary = await page.evaluate(async (id) => {
    const token = localStorage.getItem('access_token');
    const response = await fetch(`/api/v1/costs/summary?subscription_id=${id}`, { headers: { Authorization: `Bearer ${token}` } });
    if (!response.ok) throw new Error(`Cost summary returned ${response.status}`);
    return response.json() as Promise<{ total_monthly_spend: number | string }>;
  }, subscriptions.alpha.id);
  const amount = Number(summary.total_monthly_spend).toLocaleString(undefined, { maximumFractionDigits: 2 });
  await expect(page.getByRole('heading', { name: 'Cost Explorer' })).toBeVisible();
  await expect(page.getByText(`$${amount}`, { exact: true }).first()).toBeVisible();
  await expect(page.getByRole('img', { name: 'Daily expenditure area chart' })).toBeVisible();
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Cloud cost command center' })).toBeVisible();
  await expect(page.getByText('Current month', { exact: true }).first()).toBeVisible();
});

test('financial pages expose evidence and a read-only simulator', async ({ page, login }) => {
  test.setTimeout(90_000);
  await login(page);
  await page.goto('/forecast');
  await expect(page.getByRole('heading', { name: 'Cost forecasting' })).toBeVisible();
  await page.getByRole('button', { name: 'Regenerate' }).click();
  await expect(page.getByRole('heading', { name: 'Forecast estimates and intervals' })).toBeVisible();
  await page.goto('/intelligence');
  await page.getByRole('button', { name: 'Analyze' }).click();
  await expect(page.getByText('Source:', { exact: false })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Read-only cost scenario' })).toBeVisible();
  await page.getByRole('combobox', { name: 'Resource' }).click();
  await page.getByRole('option', { name: /\/month/ }).first().click();
  await page.getByRole('button', { name: 'Estimate' }).click();
  await expect(page.getByText('Monthly savings: conservative', { exact: false })).toBeVisible();
  await page.goto('/waste');
  await expect(page.getByRole('heading', { name: 'Waste evidence' })).toBeVisible();
  await page.goto('/recommendations');
  await expect(page.getByRole('heading', { name: 'Recommendations' })).toBeVisible();
  await page.goto('/alerts');
  await expect(page.getByRole('heading', { name: 'Alerts', exact: true })).toBeVisible();
});

test('CSV report is generated and downloads from the isolated fixture', async ({ page, login }) => {
  await login(page);
  await page.goto('/reports');
  await expect(page.getByRole('heading', { name: 'Reports' })).toBeVisible();
  await page.getByRole('combobox', { name: 'Format' }).click();
  await page.getByRole('option', { name: 'CSV' }).click();
  await page.getByRole('button', { name: 'Generate Report' }).click();
  await expect(page.locator('table tbody tr').first()).toContainText('CSV');
  const download = page.waitForEvent('download');
  await page.locator('table tbody tr').first().getByRole('button', { name: 'Download' }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/\.csv$/i);
});
