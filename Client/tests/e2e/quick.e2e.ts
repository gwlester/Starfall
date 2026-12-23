import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Quick games (R44-4): the admin makes some; another player sees them in the open games.

test('an admin makes quick games and a player sees them to join', async ({ page }) => {
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	await page.getByLabel('how many quick games').selectOption('3');
	await page.getByRole('button', { name: 'Make quick games' }).click();
	await expect(page.getByTestId('quick-msg')).toHaveText('Made 3 quick games.');
	await asDevUser(page, 'player1');
	await expect(page.getByText(/^Quick game for \d/).first()).toBeVisible();
	await expect(page.locator('h2', { hasText: 'Open games you can join' })).not.toHaveText(/\(0\)/);
});

test('an admin makes a real-time quick game', async ({ page }) => {
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	await page.getByLabel('how many quick games').selectOption('1');
	await page.getByLabel('quick game time limit').selectOption('m5');
	await page.getByRole('button', { name: 'Make quick games' }).click();
	await expect(page.getByTestId('quick-msg')).toHaveText('Made 1 quick game.');
	await asDevUser(page, 'player1');
	await expect(page.getByText(/^Quick real-time game for \d/).first()).toBeVisible();
});
