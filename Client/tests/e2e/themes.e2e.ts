import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// ToDo 11: creators' themes: make one, upload a picture (cleaned by the server), use it in a game; admin review.

const SHIP = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28" onload="alert(1)">
<script>alert(2)</script><path id="e2e-hull" d="M14 2 L26 26 L2 26 Z" fill="currentColor"/></svg>`;
const STAR = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -8 16 16"><rect x="-5" y="-5" width="10" height="10" fill="currentColor"/></svg>`;

test('a creator makes a theme with pictures, plays in it, and an admin approves it', async ({ page }) => {
	page.on('dialog', (d) => d.accept(''));
	await asDevUser(page, 'player1');
	await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Themes' }).click();
	await page.getByRole('button', { name: 'New theme' }).click();
	await page.getByLabel('Name', { exact: true }).fill('E2E Neon');
	await page.getByLabel('Colors: accent').fill('#ff00ff');
	await page.getByLabel('Picture: ship: scout').setInputFiles({ name: 'scout.svg', mimeType: 'image/svg+xml', buffer: Buffer.from(SHIP) });
	await page.getByLabel('Picture: star (drawn in each star type’s color)').setInputFiles({ name: 'star.svg', mimeType: 'image/svg+xml', buffer: Buffer.from(STAR) });
	const check = page.getByTestId('theme-check');
	await expect(check).toContainText('picture ship_scout: removed');                  // the script and onload went
	const preview = page.getByTestId('theme-preview');
	await expect(preview.locator('path[d="M14 2 L26 26 L2 26 Z"]')).toHaveCount(1);
	expect(await preview.innerHTML()).not.toContain('alert');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByRole('status')).toHaveText('Saved.');
	const row = page.locator('[data-theme="E2E Neon"]');
	await expect(row).toContainText('private');

	// a private theme: an invitation game only
	await page.goto('/create');
	await page.getByLabel('Name').fill('Neon game');
	await page.getByLabel('Players', { exact: true }).selectOption('2');
	await page.getByLabel('Seat 2 kind').selectOption('ai');
	await page.getByLabel('Scenario').selectOption('space_gamer_2');
	await page.getByLabel('Turn time limit').selectOption('');
	await page.locator('#cArt').selectOption({ label: 'E2E Neon (yours, private)' });
	await expect(page.locator('#cVis')).toHaveValue('invite');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('heading', { name: 'Neon game' })).toBeVisible();
	await expect(page.getByText('Look: E2E Neon')).toBeVisible();
	await page.getByRole('button', { name: /Start/ }).click();
	await page.getByRole('link', { name: /Play/ }).first().click();
	await expect(page.getByTestId('status')).toContainText('Turn 1');
	await expect(page.locator('.map rect[width="10"][height="10"]').first()).toBeVisible();   // the theme's star
	await expect.poll(() => page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--accent').trim())).toBe('#ff00ff');

	// offer it; the admin approves; another creator sees it
	await page.goto('/themes');
	await page.locator('[data-theme="E2E Neon"]').getByRole('button', { name: 'Offer to everyone' }).click();
	await expect(page.locator('[data-theme="E2E Neon"]')).toContainText('waiting for an admin');
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	await page.locator('[data-review-theme]').filter({ hasText: 'E2E Neon' }).getByRole('button', { name: 'Approve', exact: true }).click();
	await expect(page.getByRole('status')).toContainText('is public');
	await asDevUser(page, 'player2');
	await page.goto('/themes');
	await expect(page.locator('[data-theme="E2E Neon"]')).toBeVisible();
	await page.goto('/create');
	await expect(page.locator('#cArt option', { hasText: 'E2E Neon' })).toHaveCount(1);
});
