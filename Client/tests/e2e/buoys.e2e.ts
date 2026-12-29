import { expect, test } from './fixtures.ts';
import { newGame, openGame, unfold } from './util.ts';

// Optional rules Sensor buoys and Reports from occupied colonies. The research and a conquest take many turns, so the test puts their results into what the page is told.
test('buoys are bought, left on the way and shown with what they see; people under an occupier report', async ({ page, request }) => {
	const id = await newGame(request, 'Buoys', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['V_sensor_buoys', 'W_resistance'] }, 3);
	let star = '';
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), c = v.production.colonies[0], [x, y] = v.me.entry;
		star = c.star;
		c.buoy_offer = { cost: 1 };
		c.watch_offer = { now: 2 };
		expect(v.buoys).toEqual({ store: 0, range: 1, life: 8, out: [] });              // (from the server itself)
		v.buoys = { store: 2, range: 2, life: 8, out: [{ pos: [x + 3, y], left: 5 }] };
		v.fleets.push({ owner: v.me.id, at: null, pos: [x, y], destination: star, route: [[x - 4, y]], stops: [[x - 3, y], [x - 4, y]], mine: true, id: 'x1', name: 'Layer', ships: { scout: 2 }, lays: 2 },
			{ owner: v.players.find((p: { id: string }) => p.id !== v.me.id).id, at: star, pos: null, mine: false, ships: { corvette: 3 }, told: 4 });
		await r.fulfill({ response: res, json: v });
	});
	const sent: { type: string }[][] = [];
	await page.route('**/runs/*/ask/{orders,production}', async (r) => {                       // (the server knows of none of these)
		if (r.request().method() === 'POST') sent.push(r.request().postDataJSON().orders ?? [{ type: 'production', ...r.request().postDataJSON() }]);
		await r.fulfill({ json: { ok: true } });
	});
	page.on('dialog', (d) => d.accept());
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await unfold(dlg);
	await expect(dlg.locator('[data-buoys]')).toContainText('1 EDP each; 2 in store');
	await dlg.getByLabel('Sensor buoys', { exact: true }).fill('3');
	await dlg.getByLabel('Counter-intelligence EDP').fill('2');
	await expect(dlg.getByTestId('spend')).toContainText('5 out of');
	await page.screenshot({ path: test.info().outputPath('production.png') });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	expect(JSON.stringify(sent.at(-1))).toContain('"buoys":3,"watch":2');

	await expect(page.locator('[data-buoy="5"] title')).toHaveText('Your sensor buoy: works for 5 more turns');
	await page.locator('[data-fleet="x1"]').click();
	const box = page.locator('[data-lay]').first();
	await box.getByRole('button', { name: 'Leave a buoy' }).click();
	await box.getByLabel("Where on this turn's way").fill('50');
	await expect(box).toContainText("after 50% of this turn's way");
	await expect(box).toContainText('1 in store');
	await expect(page.locator('[data-buoy="planned"]')).toHaveCount(1);
	await expect.poll(() => sent.at(-1)).toContainEqual({ type: 'lay_buoy', fleet_id: 'x1', share: 50 });
	await page.screenshot({ path: test.info().outputPath('map.png') });
	await page.locator(`[data-star="${star}"]`).click();
	await expect(page.locator('[data-told]').first()).toHaveText('your people here report this; it may be wrong');
	await page.screenshot({ path: test.info().outputPath('star.png') });
});
