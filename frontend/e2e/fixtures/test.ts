import { test as base, expect, type Page } from '@playwright/test';

const password = process.env.E2E_TEST_PASSWORD;
if (!password) throw new Error('E2E_TEST_PASSWORD is required for isolated E2E tests');

export const users = {
  alice: { email: 'e2e-alice@example.com', password },
  bob: { email: 'e2e-bob@example.com', password },
} as const;
export const subscriptions = {
  alpha: { id: '10000000-0000-0000-0000-000000000001', name: 'E2E Alpha' },
  beta: { id: '10000000-0000-0000-0000-000000000002', name: 'E2E Beta' },
  foreign: { id: '10000000-0000-0000-0000-000000000003', name: 'E2E Foreign' },
} as const;

export async function login(page: Page, user: { email: string; password: string } = users.alice) {
  await page.goto('/login');
  await page.getByRole('textbox', { name: 'Email' }).fill(user.email);
  await page.getByLabel('Password').fill(user.password);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await expect(page.getByRole('main')).toBeVisible();
}

export const test = base.extend<{ users: typeof users; subscriptions: typeof subscriptions; login: typeof login }>({
  users: async ({}, use) => use(users),
  subscriptions: async ({}, use) => use(subscriptions),
  login: async ({}, use) => use(login),
});
export { expect };
