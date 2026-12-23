import { expect, test } from '@playwright/test';
import { newGame, openDemo, openGame } from './util.ts';

// Step 5 of the new client (R40-2): chat, standing orders, feedback, resigning.

test('a chat message reaches another player, who sees it as unread', async ({ page, browser }) => {
	await openDemo(page, 'player1');
	await page.getByRole('tab', { name: 'Chat' }).click();
	await page.getByLabel('Message').fill('Hello from player1');
	await page.getByLabel('Message').press('Enter');
	await expect(page.locator('[data-msg]').last()).toContainText('Hello from player1');

	const ctx = await browser.newContext();
	const p2 = await ctx.newPage();
	await openDemo(p2, 'player2');
	await p2.getByRole('tab', { name: 'Fleets' }).click();
	await expect(p2.getByRole('tab', { name: /Chat/ }).getByLabel(/unread/)).toBeVisible();
	await p2.getByRole('tab', { name: /Chat/ }).click();
	await expect(p2.getByText('Hello from player1')).toBeVisible();
	await ctx.close();
});

test('standing orders for the empire and for one fleet are saved with the orders', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('tab', { name: 'More' }).click();
	await page.getByLabel('In battle').selectOption('weakest');
	await page.getByRole('button', { name: 'Use these orders' }).click();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await expect(page.getByText(/Now: aim at their weakest ships/)).toBeVisible();

	await page.getByRole('tab', { name: 'Fleets' }).click();
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await page.getByText("This fleet's standing orders").click();
	await page.getByLabel('Withdraw').selectOption('never');
	await page.getByRole('button', { name: 'Use for this fleet' }).click();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await page.reload();
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await expect(page.getByText("This fleet's standing orders")).toContainText('never withdraw');
});

test('feedback is sent from the game', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('tab', { name: 'More' }).click();
	await page.getByRole('button', { name: 'Feedback…' }).click();
	await page.getByLabel('Your feedback').fill('The map is lovely.');
	await page.getByRole('dialog').getByRole('button', { name: 'Send' }).click();
	await expect(page.getByRole('status')).toContainText('your feedback was sent');
	await page.getByRole('tab', { name: 'Fleets' }).click();
});

test('a player resigns and can still look around', async ({ page, request }) => {
	const id = await newGame(request, 'Resign me', { scenario: 'space_gamer_2' });
	await openGame(page, id);
	await page.getByRole('tab', { name: 'More' }).click();
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: 'Resign…' }).click();
	await expect(page.getByRole('status')).toContainText('You have resigned.');
	await expect(page.getByText(/You resigned from this game/)).toBeVisible();
	await expect(page.getByRole('button', { name: 'End turn' })).toBeDisabled();
	await page.getByRole('tab', { name: 'Fleets' }).click();
});
