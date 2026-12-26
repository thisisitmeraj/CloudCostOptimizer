import { test, expect } from './fixtures/test';

test('owner can select either subscription and selection survives reload', async ({ page, login, subscriptions }) => {
  await login(page);
  const picker = page.getByRole('combobox', { name: 'Active subscription' }).first();
  await expect(picker).toContainText(subscriptions.alpha.name);
  await picker.click();
  await page.getByRole('option', { name: subscriptions.beta.name }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('cco.subscription'))).toBe(subscriptions.beta.id);
  await page.reload();
  await expect(page.getByRole('combobox', { name: 'Active subscription' }).first()).toContainText(subscriptions.beta.name);
});

test('foreign subscription is denied by API and omitted from selector', async ({ page, request, users, subscriptions, login }) => {
  await login(page);
  const token = await page.evaluate(() => localStorage.getItem('access_token'));
  const authorized = await request.get(`/api/v1/costs/summary?subscription_id=${subscriptions.alpha.id}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(authorized.status()).toBe(200);
  const denied = await request.get(`/api/v1/costs/summary?subscription_id=${subscriptions.foreign.id}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(denied.status()).toBe(403);
  const anonymous = await request.get(`/api/v1/costs/summary?subscription_id=${subscriptions.alpha.id}`);
  expect(anonymous.status()).toBe(401);
  const picker = page.getByRole('combobox', { name: 'Active subscription' }).first();
  await picker.click();
  await expect(page.getByRole('option', { name: subscriptions.foreign.name })).toHaveCount(0);
  expect(users.alice.email).not.toBe(users.bob.email);
});

test('late response from a prior subscription does not replace current data', async ({ page, request, subscriptions, login }) => {
  await login(page);
  const token = await page.evaluate(() => localStorage.getItem('access_token'));
  const beta = await (await request.get(`/api/v1/costs/summary?subscription_id=${subscriptions.beta.id}`, {
    headers: { Authorization: `Bearer ${token}` },
  })).json();
  let release: () => void = () => {};
  const held = new Promise<void>((resolve) => { release = resolve; });
  let intercepted = false;
  await page.route('**/costs/summary?*', async (route) => {
    if (route.request().url().includes(subscriptions.alpha.id) && !intercepted) {
      intercepted = true;
      await held;
    }
    await route.continue();
  });
  await page.reload();
  await expect.poll(() => intercepted).toBe(true);
  const picker = page.getByRole('combobox', { name: 'Active subscription' }).first();
  await picker.click();
  await page.getByRole('option', { name: subscriptions.beta.name }).click();
  release();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('cco.subscription'))).toBe(subscriptions.beta.id);
  const expected = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(Number(beta.total_monthly_spend));
  await expect(page.getByText(expected, { exact: true }).first()).toBeVisible();
});

test('rapid repeated subscription switching settles on the latest selection', async ({ page, subscriptions, login }) => {
  await login(page);
  for (const name of [subscriptions.beta.name, subscriptions.alpha.name, subscriptions.beta.name]) {
    await page.getByRole('combobox', { name: 'Active subscription' }).first().click();
    await page.getByRole('option', { name }).click();
  }
  await expect.poll(() => page.evaluate(() => localStorage.getItem('cco.subscription'))).toBe(subscriptions.beta.id);
  await expect(page.getByRole('combobox', { name: 'Active subscription' }).first()).toContainText(subscriptions.beta.name);
  await page.reload();
  await expect(page.getByRole('combobox', { name: 'Active subscription' }).first()).toContainText(subscriptions.beta.name);
});
