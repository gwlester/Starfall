import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Turn time limits: real-time games (minutes), what a missed limit does, and the settings in the list and the game.

test('a real-time game counts down in minutes and seconds and shows its settings', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByLabel('Name').fill('Blitz');
	await page.getByLabel('Players', { exact: true }).selectOption('2');
	await page.getByLabel('Seat 2 kind').selectOption('ai');
	await page.getByLabel('Scenario').selectOption('space_gamer_2');
	await page.getByLabel('Turn time limit').selectOption('m5');
	await page.getByLabel('A player who misses the time limit').selectOption('skip');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('heading', { name: 'Blitz' })).toBeVisible();
	await expect(page.getByTestId('game-settings')).toContainText('5 minutes per turn (real time)');
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: /Start/ }).click();

	await page.goto('/');
	const card = page.locator('[data-game="Blitz"]').first();
	await expect(card).toContainText('5 minutes per turn (real time)');
	await expect(card).toContainText(/⏱ [45]:\d\d left/);
	await card.getByText('Settings').click();
	await expect(card.getByTestId('game-settings')).toContainText('the turn is skipped');

	await card.getByRole('link', { name: 'Play' }).click();
	const left = page.getByTestId('time-left');
	await expect(left).toHaveText(/⏱ [45]:\d\d/);
	const first = await left.textContent();
	await expect(left).not.toHaveText(first!, { timeout: 3000 });     // it counts down
	await page.getByRole('button', { name: 'Game settings' }).click();
	await expect(page.getByRole('dialog').getByTestId('game-settings')).toContainText('Missing the time limit');
});

test('a game with days counts down in days and hours', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByLabel('Name').fill('Slow game');
	await page.getByLabel('Players', { exact: true }).selectOption('2');
	await page.getByLabel('Seat 2 kind').selectOption('ai');
	await page.getByLabel('Scenario').selectOption('space_gamer_2');
	await page.getByLabel('Turn time limit').selectOption('2');
	await page.getByRole('button', { name: 'Create' }).click();
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: /Start/ }).click();
	await page.goto('/');
	await expect(page.locator('[data-game="Slow game"]').first()).toContainText(/⏱ 1 d 23 h left/);
});
