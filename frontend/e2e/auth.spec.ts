import { test, expect } from './fixtures/test';

test('valid login, logout, and protected route', async ({ page, users, login }) => {
  await page.goto('/agents');
  await expect(page).toHaveURL(/\/login$/);
  await login(page, users.alice);
  await expect(page.getByRole('button', { name: 'Account menu' })).toBeVisible();
  await page.getByRole('button', { name: 'Account menu' }).click();
  await page.getByRole('menuitem', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect.poll(() => page.evaluate(() => localStorage.getItem('access_token'))).toBeNull();
  await page.goto('/agents');
  await expect(page).toHaveURL(/\/login$/);
});

test('invalid login and invalid token cannot open protected data', async ({ page, users }) => {
  await page.goto('/login');
  await page.getByRole('textbox', { name: 'Email' }).fill(users.alice.email);
  await page.getByLabel('Password').fill('incorrect');
  await page.getByRole('button', { name: 'Sign In' }).click();
  await expect(page.getByText('Invalid credentials')).toBeVisible();
  await page.evaluate(() => localStorage.setItem('access_token', 'invalid-token'));
  await page.goto('/');
  await expect(page).toHaveURL(/\/login$/);
});

test('account switch clears prior selection', async ({ page, users, subscriptions, login }) => {
  await login(page, users.alice);
  await page.evaluate((id) => localStorage.setItem('cco.subscription', id), subscriptions.beta.id);
  await page.getByRole('button', { name: 'Account menu' }).click();
  await page.getByRole('menuitem', { name: 'Sign out' }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('cco.subscription'))).toBeNull();
  await login(page, users.bob);
  await expect.poll(() => page.evaluate(() => localStorage.getItem('cco.subscription'))).toBe(subscriptions.foreign.id);
  await expect(page.getByText(subscriptions.alpha.name, { exact: true })).toHaveCount(0);
});
