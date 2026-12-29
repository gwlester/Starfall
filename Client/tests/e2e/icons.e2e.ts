import { expect, test } from './fixtures.ts';
import { newGame, openGame, unfold } from './util.ts';

// Ship and planet pictures of the game's look, beside the words, in the game itself.

const shot = async (page: import('@playwright/test').Page, name: string) => {
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/${name}.png` });
};

test('the opening purchase and production show each ship type', async ({ page, request }) => {
	await openGame(page, await newGame(request, 'Icons opening', { scenario: 'standard' }));
	const op = page.getByRole('dialog', { name: 'Opening purchase' });
	await expect(op.locator('[data-pic="scout"] svg')).toBeVisible();
	await expect(op.locator('[data-pic="corvette"] svg')).toBeVisible();
	await shot(page, 'opening');

	await openGame(page, await newGame(request, 'Icons production', { scenario: 'space_gamer_2' }, 3));
	const pr = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await unfold(page.getByRole('dialog', { name: /Production at the end of turn 4/ }));
	await expect(pr.locator('[data-pic="scout"] svg').first()).toBeVisible();
	await shot(page, 'production');
});

test('the fleet list, Manage fleets and the star card show ships and planets', async ({ page, request }) => {
	await openGame(page, await newGame(request, 'Icons fleets', { scenario: 'space_gamer_2' }));
	const row = page.locator('[data-fleet-row]').first();
	await expect(row.locator('[data-pic] svg').first()).toBeVisible();
	await row.getByRole('button').first().click();
	await shot(page, 'fleets');
	const star = (await row.getByRole('button').first().innerText()).match(/ at '([^']+)'/)![1];
	await page.locator('[data-manage]').click();
	const dlg = page.getByRole('dialog', { name: /Manage fleets/ });
	await expect(dlg.locator('.chip [data-pic] svg').first()).toBeVisible();
	await shot(page, 'manage');
	await dlg.getByRole('button', { name: 'Cancel' }).click();

	await page.goto(page.url().split('#')[0] + '#star=' + star);
	await page.reload();
	const card = page.locator(`[data-card="${star}"]`);
	await expect(card.locator('.planet [data-pic] svg').first()).toBeVisible();
	await expect(card.getByTestId('ships-here').locator('[data-pic] svg').first()).toBeVisible();
	await shot(page, 'starcard');
});

test('ship pictures in Manage fleets sit on the panel color (Parchment draws them in dark ink)', async ({ page, request }) => {
	await page.goto('/');
	await page.evaluate(() => localStorage.setItem('art', 'parchment'));
	await openGame(page, await newGame(request, 'Icons parchment', { scenario: 'space_gamer_2' }));
	await page.locator('[data-fleet-row]').first().getByRole('button').first().click();
	await page.locator('[data-manage]').click();
	const dlg = page.getByRole('dialog', { name: /Manage fleets/ });
	const bg = await dlg.evaluate((d) => getComputedStyle(d).backgroundColor);
	await expect(dlg.locator('.chip').first()).toHaveCSS('background-color', bg);
	await shot(page, 'chips');
});
