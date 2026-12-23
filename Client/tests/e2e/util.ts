import { expect, type Page } from '@playwright/test';

export async function asDevUser(page: Page, user: string) {
	await page.goto('/new/');
	await page.getByLabel('Dev mode: act as a test user').selectOption(user);
	await expect(page.getByText(`${user} (dev)`)).toBeVisible();
}

/** The dev server's demo game, opened from the lobby. */
export async function openDemo(page: Page, user = 'player1') {
	await asDevUser(page, user);
	await page.getByRole('link', { name: 'Play' }).first().click();
	await expect(page.getByTestId('status')).toContainText('Turn');
}
