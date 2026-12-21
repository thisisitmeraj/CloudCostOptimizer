import { test, expect } from './fixtures/test';

test('natural-language goal produces a deterministic, evidence-backed workflow', async ({ page, login }) => {
  await login(page);
  await page.goto('/agents');
  await expect(page.getByRole('heading', { name: 'Agent Control' })).toBeVisible();
  await expect(page.getByText('Financial calculations remain deterministic.', { exact: false })).toBeVisible();
  await expect(page.getByText('LLM provider unavailable')).toBeVisible();
  await page.getByRole('textbox', { name: 'Describe your financial goal' }).fill('Investigate an unexpected spending spike');
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByText('awaiting approval', { exact: true }).first()).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Evidence and agent findings' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Activity and audit history' })).toBeVisible();
  await expect(page.getByText('Recovery checkpoint:', { exact: false }).first()).toBeVisible();
  await page.reload();
  await page.getByRole('button', { name: /Investigate unexpected spending.*awaiting approval/i }).first().click();
  await expect(page.getByRole('heading', { name: 'Ranked optimization plan' })).toBeVisible();
});

test('approval gates simulated execution and records the outcome', async ({ page, login }) => {
  await login(page);
  await page.goto('/agents');
  await page.getByRole('textbox', { name: 'Describe your financial goal' }).fill('Identify low risk savings opportunities');
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByText('awaiting approval', { exact: true }).first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run approved simulation' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Approve top action' }).click();
  await expect(page.getByRole('dialog')).toContainText('Approval binds your account');
  await page.getByRole('dialog').getByRole('button', { name: 'Confirm' }).click();
  await expect(page.getByRole('button', { name: 'Run approved simulation' })).toBeVisible();
  await page.getByRole('button', { name: 'Run approved simulation' }).click();
  await expect(page.getByRole('dialog')).toContainText('No Azure resource changes');
  await page.getByRole('dialog').getByRole('button', { name: 'Confirm' }).click();
  await expect(page.getByText('simulated', { exact: true }).first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run approved simulation' })).toHaveCount(0);
});

test('rejecting a workflow records a terminal decision', async ({ page, login }) => {
  await login(page);
  await page.goto('/agents');
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByText('awaiting approval', { exact: true }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Reject', exact: true }).click();
  await expect(page.getByRole('dialog')).toContainText('This decision is recorded');
  await page.getByRole('dialog').getByRole('button', { name: 'Confirm' }).click();
  await expect(page.getByText('rejected', { exact: true }).first()).toBeVisible();
});
