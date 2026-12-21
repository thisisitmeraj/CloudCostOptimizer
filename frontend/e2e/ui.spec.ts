import { test, expect } from './fixtures/test';

const routes = [
  ['Overview', '/'], ['Cost Explorer', '/costs'], ['Resources & waste', '/waste'],
  ['Cost intelligence', '/intelligence'], ['Optimization', '/recommendations'],
  ['Forecasting', '/forecast'], ['Agent Control', '/agents'],
  ['Budgets & alerts', '/alerts'], ['Reports', '/reports'], ['Settings', '/settings'],
] as const;

test('desktop navigation reaches every existing page without browser errors', async ({ page, users, login }) => {
  const errors: string[] = [];
  const serverFailures: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('response', response => {
    if (response.status() >= 500) serverFailures.push(`${response.status()} ${response.url()}`);
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page, users.alice);
  for (const [name, path] of routes) {
    await page.getByRole('link', { name, exact: true }).first().click();
    await expect(page).toHaveURL(new RegExp(`${path === '/' ? '/$' : `${path}$`}`));
    await expect(page.locator('main')).toBeVisible();
  }
  expect(errors).toEqual([]);
  expect(serverFailures).toEqual([]);
});

test('tablet and mobile navigation remain usable without document overflow', async ({ page, users, login }) => {
  await login(page, users.alice);
  for (const width of [820, 390]) {
    await page.setViewportSize({ width, height: 844 });
    await page.getByRole('button', { name: 'Open navigation' }).click();
    await page.getByRole('link', { name: 'Reports', exact: true }).last().click();
    await expect(page).toHaveURL(/\/reports$/);
    await expect(page.getByRole('button', { name: 'Open navigation' })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, `horizontal overflow at ${width}px`).toBeLessThanOrEqual(1);
  }
});

test('theme choice persists after reload and keyboard skip link reaches content', async ({ page, users, login }) => {
  await login(page, users.alice);
  await page.goto('/settings');
  const initial = await page.evaluate(() => localStorage.getItem('cco.theme'));
  await page.getByRole('button', { name: /Switch to (light|dark) theme/ }).last().click();
  const chosen = await page.evaluate(() => localStorage.getItem('cco.theme'));
  expect(chosen).toMatch(/^(light|dark)$/);
  expect(chosen).not.toBe(initial);
  await page.reload();
  await expect(page.getByText(`Current theme: ${chosen}.`, { exact: false })).toBeVisible();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#main-content$/);
  await expect(page.locator('#main-content')).toBeVisible();
});

test('visible login and agent forms expose accessible labels', async ({ page, users, login }) => {
  await page.goto('/login');
  await expect(page.getByRole('textbox', { name: 'Email' })).toBeVisible();
  await expect(page.getByLabel('Password')).toBeVisible();
  await login(page, users.alice);
  await page.goto('/agents');
  await expect(page.getByRole('textbox', { name: 'Describe your financial goal' })).toBeVisible();
  await expect(page.getByRole('combobox', { name: 'Reasoning mode' })).toBeVisible();
  await expect(page.getByRole('combobox', { name: 'Active subscription' }).first()).toBeVisible();
});
