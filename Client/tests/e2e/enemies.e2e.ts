import { expect, test } from './fixtures.ts';
import { newGame, openGame } from './util.ts';

// The server gives the fleets of others no id (it would tell which is which from turn to turn), so nothing may count on one.
test('a player who sees several enemy fleets can still play', async ({ page, request }) => {
	const id = await newGame(request, 'Crowd', { scenario: 'space_gamer_2', turns: 44 }, 1);
	let at = '';
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), f = v.fleets.find((x: { mine: boolean; at: string }) => x.mine && x.at);
		const owner = v.players.find((p: { me?: boolean }) => !p.me).id, other = { id: null, owner, mine: false, at: f.at, pos: f.pos, task_force: false };
		at = f.at;
		v.fleets.push({ ...other, ships: { cruiser: 2 } }, { ...other, ships: { scout: 1 } });
		await r.fulfill({ response: res, json: v });
	});
	await openGame(page, id);
	await expect(page.locator('g.fleet rect[stroke]')).toHaveCount(0);            // (none of them looks selected)
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await expect(page.getByRole('heading', { name: 'Enemy ships seen (2)' })).toBeVisible();
	await page.locator(`[data-star="${at}"]`).click();
	const here = page.getByTestId('ships-here');
	await expect(here).toContainText('2 cruiser');
	await expect(here).toContainText('1 scout');
});
