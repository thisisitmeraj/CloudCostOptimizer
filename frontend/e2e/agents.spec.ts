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

test('mock advisory response is labelled and cannot expose execution controls', async ({ page, login }) => {
  await login(page);
  await page.route('**/workflows/llm-status?*', async (route) => {
    await route.fulfill({ json: { configured: true, available: true, connectivity_verified: false } });
  });
  await page.route(/\/workflows\/[0-9a-f-]+\?/, async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const response = await route.fetch();
    const detail = await response.json();
    if (detail.run?.plan_json?.reasoning) {
      detail.run.plan_json.reasoning = {
        mode: 'llm_assisted', summary: 'Mock advisory response', evidence_refs: [],
        limitations: 'Browser fixture only', validation: 'partial',
      };
    }
    await route.fulfill({ response, json: detail });
  });
  await page.goto('/agents');
  await page.getByRole('textbox', { name: 'Describe your financial goal' }).fill('Investigate unusual spending');
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByText('Mock advisory response')).toBeVisible();
  await expect(page.getByText('Partial LLM advice')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run approved simulation' })).toHaveCount(0);
});
