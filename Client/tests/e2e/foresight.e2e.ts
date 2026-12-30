import { expect, test } from './fixtures.ts';
import { newGame, openGame, openMore } from './util.ts';

// The optional rule Foresight and deception. The research takes many turns, so the test puts its results into what the page is told.
test('what was seen last, statistics, forecasts, and the standing orders that deceive', async ({ page, request }) => {
	const id = await newGame(request, 'Foresight', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['T_foresight'] }, 1);
	let enemy = '', mine = '';
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), f = v.fleets.find((x: { mine: boolean; at: string }) => x.mine && x.at);
		const p = v.players.find((x: { me?: boolean }) => !x.me);
		enemy = p.id;
		mine = f.id;
		Object.assign(p, { met: true, side_name: 'Alp', real_name: 'Alp', real_color: '#3ddc84', color: '#3ddc84', race: 'alp', met_turn: 2, met_star: f.at });
		expect(v.foresight).toEqual({ level: 0, statistics: null, foretold: {} });                       // (the rule is on: this much comes from the server)
		v.me.techs.push('false_signals', 'false_course');
		f.signals = 'stronger';
		v.fleets.push({ id: null, owner: enemy, mine: false, task_force: false, at: null, pos: [f.pos[0] + 3, f.pos[1]], ships: { cruiser: 2 }, bound_for: f.at },
			{ id: null, owner: enemy, mine: false, task_force: false, at: f.at, pos: f.pos, ships: { scout: 1 }, bound_for: '', came_from: 'Regulus' });
		v.systems = v.systems.filter((s: { name: string }) => s.name !== 'Regulus');
		v.systems.push({ name: 'Regulus', color: 'blue', seen: 1, planets: [{ index: 0, type: 'terran', capacity: 60, mineral_rich: false, bonus: 0, settle_as: 'terran', colony: { owner: enemy, shield: true, population: 40, factories: 3, missile_bases: 2 } }] });
		v.foresight = { level: 3, statistics: [{ player: enemy, points: 3, colonies: 1, stars: 1, population: 40, counted: 1, oldest: 1 }], foretold: { [enemy]: { techs: ['speed_3'], paying: { shields: 12 } } } };
		await r.fulfill({ response: res, json: v });
	});
	const sent: { type: string; signals?: string; course?: string; fleet_id?: string }[][] = [], answers: number[] = [];
	page.on('response', async (r) => {
		if (!r.url().endsWith('/ask/orders') || r.request().method() !== 'POST') return;
		sent.push(r.request().postDataJSON().orders);
		answers.push(r.status());
	});
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end/ });
	if (await dlg.count()) await page.keyboard.press('Escape');
	await expect(page.locator('g.colony.old')).toHaveCount(1);
	await expect(page.locator('line[data-bound="to"]')).toHaveCount(1);
	await expect(page.locator('line[data-bound="from"]')).toHaveCount(1);
	const tab = page.getByRole('tabpanel');
	await expect(tab.locator('[data-bound]')).toHaveText([/on its way to/, "(came from 'Regulus', destination unknown)"]);
	await expect(tab.locator('[data-signals]')).toHaveText('looks twice as big');
	await page.locator('[data-star="Regulus"]').click();
	const card = page.locator('[data-card="Regulus"]');
	await expect(card).toContainText('What you knew on turn 1');
	await expect(card).toContainText('Alp colony, 40 million, shielded, 3 factories, 2 missile bases');
	await page.screenshot({ path: test.info().outputPath('map.png') });

	await page.locator(`[data-fleet-row="${mine}"] button.row`).click();
	const st = page.locator('[data-fleet-standing]');
	await st.locator('summary').click();
	await st.getByLabel('To others, this fleet').selectOption('weaker');
	await st.getByLabel('Forecasts of others show it going to').selectOption('Regulus');
	await st.getByLabel('Forecasts of others show it coming from').selectOption('Regulus');
	await st.locator('[data-standing-use]').click();
	await expect.poll(() => sent.at(-1)?.find((o) => o.type === 'standing')).toMatchObject({ fleet_id: mine, signals: 'weaker', course: 'Regulus', origin: 'Regulus' });
	await expect.poll(() => answers.at(-1)).toBe(200);
	await expect(st.locator('summary')).toContainText("forecasts show it going to 'Regulus'; forecasts show it coming from 'Regulus'");
	await page.screenshot({ path: test.info().outputPath('orders.png') });

	await openMore(page);
	await expect(page.locator('[data-stat]')).toContainText('at least 3 points: 1 colony at 1 star, 40 million people in all; the oldest report is from turn 1.');
	await expect(page.locator('[data-foretold]')).toContainText('Has speed 3. Pays for shields (12 EDP so far).');
	await page.locator('[data-stat]').scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('more.png') });
	await page.getByRole('tab', { name: 'Research' }).click();
	await expect(page.getByRole('heading', { name: 'Deception' })).toBeVisible();
});
