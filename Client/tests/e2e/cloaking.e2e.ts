import { expect, test } from './fixtures.ts';
import { newGame, openGame } from './util.ts';

// The optional rule Cloaking and sensors. The research takes many turns, so the test puts it into what the page is told.
test('cloaked fleets, enemies seen unclearly and between the stars, and the standing order', async ({ page, request }) => {
	const id = await newGame(request, 'Cloaks', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['R_cloaking'] }, 1);
	let mine = '';
	const other = { id: null, owner: 'p2', mine: false, task_force: false };
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), f = v.fleets.find((x: { mine: boolean; at: string }) => x.mine && x.at);
		const enemy = v.players.find((p: { me?: boolean }) => !p.me).id;
		mine = f.id;
		v.me.techs.push('cloaking_device');
		for (const x of v.fleets) if (x.mine) x.cloak = 'off';
		f.cloak = 'on';
		v.fleets.push({ ...other, owner: enemy, at: f.at, pos: f.pos, ships: {}, dim: 'armed' }, { ...other, owner: enemy, at: null, pos: [f.pos[0] + 2, f.pos[1]], ships: { cruiser: 2 } },
			{ ...other, owner: enemy, at: null, pos: [f.pos[0] + 3, f.pos[1]], ships: { scout: 1 } });
		await r.fulfill({ response: res, json: v });
	});
	const sent: { type: string; cloak?: string; fleet_id?: string }[][] = [], answers: number[] = [];
	page.on('response', async (r) => {
		if (!r.url().endsWith('/ask/orders')) return;
		sent.push(r.request().postDataJSON().orders);
		answers.push((await r.json()).ok ? 1 : 0);
	});
	await openGame(page, id);
	await expect(page.locator('g.fleet', { hasText: '?' })).toHaveCount(1);
	await page.getByRole('tab', { name: 'Fleets' }).click();
	const panel = page.getByRole('tabpanel').filter({ hasText: 'Enemy ships seen' });
	await expect(page.locator(`[data-fleet-row="${mine}"] [data-cloaked]`)).toHaveText('cloaked');
	await expect(page.locator('[data-cloaked]')).toHaveCount(1);
	await expect(panel.getByRole('heading', { name: 'Enemy ships seen (3)' })).toBeVisible();
	await expect(panel).toContainText('some warships');
	await expect(panel).toContainText('2 cruiser');
	await expect(panel).toContainText('1 scout');
	// for one fleet
	await page.locator(`[data-fleet-row="${mine}"]`).getByRole('button').first().click();
	const box = page.locator('[data-fleet-standing]');
	await box.locator('summary').click();
	await box.getByLabel('Cloaking').selectOption('on');
	await box.getByRole('button', { name: 'Use for this fleet' }).click();
	await expect(box.locator('summary')).toContainText('cloaked where possible');
	await expect.poll(() => sent.at(-1)).toContainEqual(expect.objectContaining({ type: 'standing', fleet_id: mine, cloak: 'on' }));
	await expect.poll(() => answers.at(-1)).toBe(1);
	await page.screenshot({ path: test.info().outputPath('cloak.png') });
	// the paths
	await page.getByRole('tab', { name: 'Research' }).click();
	for (const path of ['Stealth', 'Sensors']) await expect(page.getByRole('heading', { name: path })).toBeVisible();
});
