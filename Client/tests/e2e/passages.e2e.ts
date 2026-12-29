import { expect, test } from './fixtures.ts';
import { asDevUser, newGame, openGame, payFor, unfold } from './util.ts';

// The optional rules Wormholes, Jump gates and Interdiction.

const RULES = ['P_jump_gates', 'Q_interdiction'];

test('survey ships are for sale at once, and gates and wells once they are researched', async ({ page, request }) => {
	const id = await newGame(request, 'Gates', { scenario: 'space_gamer_2', turns: 100, optional_rules: RULES }, 3);
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await unfold(dlg);
	await dlg.getByLabel('Survey ships').fill('1');
	await expect(dlg.getByLabel('Jump gate (2 parts)')).toBeDisabled();
	await expect(dlg.getByLabel('Gravity well', { exact: true })).toBeDisabled();
	await payFor(dlg, 'wormhole_theory', 1);
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByTestId('production')).toContainText('1 survey ship');
	await page.getByRole('tab', { name: 'Research' }).click();
	for (const path of ['Wormholes and gates', 'Interdiction']) await expect(page.getByRole('heading', { name: path })).toBeVisible();
	await request.post(`/api/g/${id}/force_turn`, { headers: { 'X-Dev-User': 'player1' }, data: {} });
	await page.reload();
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await expect(page.locator('[data-fleet-row]', { hasText: 'Survey Ships' })).toHaveCount(1);
});

// Where the wormholes are is different in every game, so the test puts some into what the page is told.
test('a fleet is sent through a wormhole or a gate, from its card, a star or the map', async ({ page, request }) => {
	const id = await newGame(request, 'Holes', { scenario: 'space_gamer_2', turns: 100, optional_rules: RULES }, 1);
	let home = '', saved: Record<string, unknown>[] = [];
	const asked: Record<string, string>[] = [];
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), f = v.fleets.find((x: { mine: boolean; at: string }) => x.mine && x.at);
		home = f.at;
		Object.assign(v.fleets.filter((x: { mine: boolean; at: string }) => x.mine && x.at)[1], { at: 'Sirius', pos: v.systems.find((s: { name: string }) => s.name === 'Sirius')?.pos ?? [1, 1], name: 'Faraway' });
		v.pending = saved;
		v.systems.find((s: { name: string }) => s.name === home).planets.find((p: { colony: unknown }) => p.colony).colony.gravity_well = 1;
		v.passages = { wormholes: [{ id: 'w1', name: 'Ember', loose: null, closed: 0, ends: [{ pos: f.pos, star: home }, null] }, { id: 'w2', name: 'Sable', loose: false, closed: 9, ends: [{ pos: [0.5, 3.5], star: null }, { pos: [6.062, 5.5], star: 'Arcturus' }] }],
			ruins: { Sirius: 'rubble' }, gates: [{ star: home, old: false, closed: 0 }, { star: 'Arcturus', old: true, closed: 0 }] };
		await r.fulfill({ response: res, json: v });
	});
	await page.route('**/runs/*/ask/route', async (r) => {
		const a = r.request().postDataJSON();
		if (!a.way) return r.continue();
		asked.push(a);
		await r.fulfill({ json: a.way === 'w1' ? { error: 'only survey ships go where nobody knows the other end' } : { route: [], stops: [], turns: 0 } });
	});
	await page.route('**/runs/*/ask/orders', async (r) => {
		saved = r.request().postDataJSON().orders;
		await r.fulfill({ json: { ok: true } });
	});
	await openGame(page, id);
	await expect(page.locator('[data-mouth]')).toHaveCount(3);
	await expect(page.locator('line.tunnel')).toHaveCount(1);
	await expect(page.locator(`[data-well="${home}"]`)).toHaveCount(1);
	await expect(page.locator('[data-sign]')).toHaveCount(3);
	await page.getByRole('tab', { name: 'Fleets' }).click();
	const row = page.locator('[data-fleet-row]').first();
	await row.getByRole('button').first().click();
	// from its card: refused, then through the gate
	const box = page.locator('[data-passages]');
	await expect(box.getByLabel('Wormhole or gate').locator('option')).toHaveCount(2);          // not the one that starts elsewhere
	await box.getByLabel('Wormhole or gate').selectOption('w1:1');
	await box.getByRole('button', { name: 'Go through' }).click();
	await expect(box.getByRole('alert')).toContainText('only survey ships');
	await box.getByLabel('Wormhole or gate').selectOption(`gate:${home}:Arcturus`);
	await box.getByRole('button', { name: 'Go through' }).click();
	await expect(page.locator('[data-jump]')).toContainText("Goes through the gate to 'Arcturus'");
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	expect(saved).toContainEqual(expect.objectContaining({ type: 'jump', way: 'gate', start: home, to: 'Arcturus' }));
	// from the map: the end in empty space
	await page.locator('[data-hole]').click();
	const card = page.locator('[data-spot]');
	await expect(card).toContainText("leads to 'Arcturus'");
	await expect(card).toContainText('Closed until turn 9');
	await expect(card).toContainText('It is stable');
	await page.screenshot({ path: test.info().outputPath('map.png') });
	await card.getByRole('button', { name: /through$/ }).click();
	await expect(page.locator('[data-jump]')).toContainText('and through wormhole Sable');
	await expect(page.locator('[data-jump]').locator('..')).toContainText('The fleet waits there');
	// from a star: what is there
	await page.locator('[data-star="Sirius"]').click();
	await expect(page.locator('[data-ruins]')).toContainText('nothing but rubble');
	await page.locator(`[data-star="${home}"]`).click();
	await expect(page.locator('[data-wormhole="w1:1"]')).toContainText('nobody of yours knows where it leads');
	await expect(page.locator('[data-wormhole="w1:1"]')).toContainText('You cannot tell whether it is stable');
	await expect(page.locator('[data-gate]')).toContainText('Jump gate');
	// a fleet elsewhere has none on its card, but is sent through from the star
	await page.locator('[data-fleet-row]', { hasText: 'Faraway' }).getByRole('button').first().click();
	await expect(page.locator('[data-manage]')).toBeVisible();
	await expect(box).toHaveCount(0);
	await expect(page.locator('[data-gate]').getByRole('button', { name: "Send 'Faraway' through" })).toBeVisible();
	await page.screenshot({ path: test.info().outputPath('star.png') });
	expect(asked.map((a) => a.way)).toContain('w2');
});

test('the rules are offered when a game is made', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	for (const name of ['O. Wormholes and ruins', 'P. Jump gates', 'Q. Interdiction']) await expect(page.getByText(name)).toBeVisible();
});
