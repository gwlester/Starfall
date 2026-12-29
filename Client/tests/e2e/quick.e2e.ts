import { expect, test } from './fixtures.ts';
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

test('an admin makes solo quick games; a player finds them with the filter and joining starts one', async ({ page }) => {
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	await page.getByLabel('quick game kind').selectOption('solo');
	await page.getByLabel('AIs in each solo game').selectOption('2');
	await page.getByLabel('AI level in solo games').selectOption('cowardly');
	await page.getByLabel('how many quick games').selectOption('2');
	await page.getByRole('button', { name: 'Make quick games' }).click();
	await expect(page.getByTestId('quick-msg')).toHaveText('Made 2 quick games.');
	await expect(page.getByText(/solo against 2 AIs \(cowardly\)/).first()).toBeVisible();
	await asDevUser(page, 'player2');
	const box = page.locator('#games-open');
	const label = 'Open games you can join';
	await box.getByRole('button', { name: `Filter ${label}` }).click();
	await box.getByRole('button', { name: `${label}: made by` }).click();
	await box.getByLabel('solo against AIs').check();
	await page.keyboard.press('Escape');
	const cards = box.locator('[data-game]');
	await expect(cards.first()).toContainText('Solo game against 2 AIs');
	expect(await cards.allTextContents()).toEqual(expect.arrayContaining([expect.stringMatching(/^Solo /)]));
	for (const t of await cards.allTextContents()) expect(t).toMatch(/^Solo /);
	await cards.first().getByRole('link', { name: 'Details' }).click();
	await page.getByRole('button', { name: 'Take this seat' }).first().click();
	await expect(page.getByText(/\(you\)/)).toBeVisible();                       // player2's display name may differ
	await expect(page.getByRole('link', { name: 'Play →' })).toBeVisible();           // full: started at once
});

test('an admin lists the games to keep open, and the server makes them', async ({ page }) => {
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	const add = page.getByRole('button', { name: 'Add a row' }), save = page.locator('[data-section="quick"]').getByRole('button', { name: 'Save' }), msg = page.getByTestId('keep-msg');
	await add.click();
	await add.click();
	await save.click();
	await expect(msg).toHaveText('row 2: the same players and turn time as an earlier row');
	await page.getByLabel('players, row 2').selectOption('7');
	await page.getByLabel('games to keep open, row 2').fill('1');
	await save.click();
	await expect(msg).toHaveText(/^Saved\. Made [1-4] games?\.$/);
	await page.reload();
	await expect(page.getByLabel('players, row 2')).toHaveValue('7');                          // kept
	if (process.env.SF_SHOTS) await page.locator('[data-section="quick"]').screenshot({ path: `${process.env.SF_SHOTS}/keep.png` });
	await page.getByRole('button', { name: 'Delete row 2' }).click();
	await page.getByRole('button', { name: 'Delete row 1' }).click();
	await save.click();
	await expect(msg).toHaveText('Saved.');
	await page.reload();
	await expect(page.getByText('no games are made by themselves')).toBeVisible();
});
