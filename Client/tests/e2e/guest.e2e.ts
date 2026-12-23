import { expect, test } from '@playwright/test';
import { openLessons } from './util.ts';

// Someone without an account tries the tutorial as a guest, then registers and keeps the lesson.

test('a guest tries the tutorial from Help and keeps it by registering', async ({ page }) => {
	await page.goto('/help');
	await page.getByRole('button', { name: 'Try the tutorial' }).click();
	await expect(page.getByRole('link', { name: 'Lessons' })).toBeVisible();
	await expect(page.getByRole('link', { name: 'Maps' })).toHaveCount(0);
	await page.locator('[data-lesson="basics"]').getByRole('button', { name: 'Start' }).click();
	await expect(page.getByRole('region', { name: 'Tutorial' })).toHaveAttribute('data-step', 'welcome');
	await expect(page.locator('[data-tab="chat"]')).toHaveCount(0);
	await page.goto('/create');
	await expect(page.getByText('As a guest you can do the lessons only. Back')).toBeVisible();
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'Create an account to keep your lessons' })).toBeVisible();
	const name = 'g' + Date.now().toString(36);
	await page.getByLabel('new user name').fill(name);
	await page.getByLabel('email').fill(`${name}@example.invalid`);
	await page.getByLabel('new password', { exact: true }).fill('password123');
	await page.getByRole('button', { name: 'Create account' }).click();
	await expect(page.getByRole('link', { name: 'Games' })).toBeVisible();
	await openLessons(page);
	await expect(page.locator('[data-lesson="basics"]').getByRole('button', { name: 'Continue' })).toBeVisible();
});
