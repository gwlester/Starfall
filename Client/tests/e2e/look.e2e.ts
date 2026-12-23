import { expect, test, type Page } from '@playwright/test';
import { asDevUser } from './util.ts';
import { ART_SETS } from '../../src/lib/art/sets.js';

// Whose look is used: the game's when its creator picked one, else the player's own; the player's own elsewhere.
const bg = (page: Page) => page.evaluate(() => document.documentElement.style.getPropertyValue('--bg').trim());
const color = (id: string) => ART_SETS.find((a) => a.id === id)!.ui.bg;

for (const [picked, inGame] of [['retro', 'retro'], ['minimal', 'minimal'], ['', 'parchment']])
	test(`a parchment player in a game with ${picked || 'no'} look picked plays in ${inGame}`, async ({ page }) => {
		page.on('dialog', (d) => d.accept());
		await asDevUser(page, 'player1');
		await page.goto('/account');
		await page.getByLabel('Account look').selectOption('parchment');
		await page.goto('/create');
		await page.getByLabel('Name').fill(`Look ${picked || 'none'}`);
		await page.getByLabel('Players', { exact: true }).selectOption('2');
		await page.getByLabel('Seat 2 kind').selectOption('ai');
		await page.getByLabel('Scenario').selectOption('space_gamer_2');
		await expect(page.getByLabel('Look (art set)')).toHaveValue('any');
		if (picked) await page.getByLabel('Look (art set)').selectOption(picked);
		await page.getByRole('button', { name: 'Create' }).click();
		if (!picked) await expect(page.getByText("Look: Account look (each player's own)")).toBeVisible();
		await page.getByRole('button', { name: /Start/ }).click();
		expect(await bg(page)).toBe(color('parchment'));                    // the details page is the site
		await page.getByRole('link', { name: /Play/ }).first().click();
		await expect(page.getByTestId('status')).toContainText('Turn 1');
		await expect.poll(() => bg(page)).toBe(color(inGame));
		await page.getByRole('link', { name: '← Games' }).click();
		await expect.poll(() => bg(page)).toBe(color('parchment'));         // back on the site
	});
