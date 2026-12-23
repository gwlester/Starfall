import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// A quick solo game from the Games page: the player against N AIs, started at once on a map made for it.

test('a creator starts a quick solo game against 2 AIs and lands in it', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.getByLabel('AIs in a quick solo game').selectOption('2');
	await page.getByRole('button', { name: 'Quick solo game' }).click();
	await expect(page).toHaveURL(/\/play\/[0-9a-f]+/);
	await expect(page.getByTestId('status')).toContainText('Turn');
	await page.goto('/');
	const card = page.locator('#games-mine [data-game^="Solo game against 2 AIs, 20"]').first();
	await expect(card).toContainText('no time limit');
	await expect(card.locator('.seat')).toHaveCount(3);
	await expect(card).toContainText('invitation only');
});
