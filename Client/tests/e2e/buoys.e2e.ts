import { expect, test } from './fixtures.ts';
import { newGame, openGame, payFor, unfold } from './util.ts';

test('buoys are researched, bought, loaded, and laid in a line between two clicks', async ({ page, request }) => {
	const headers = { 'X-Dev-User': 'player1' };
	const id = await newGame(request, 'Buoys', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['V_sensor_buoys', 'W_resistance'] }, 3);
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	const next = async (n: number) => {
		await expect(page.getByText('Orders saved')).toBeVisible();
		for (let i = 0; i < n; i++) await request.post(`/api/g/${id}/force_turn`, { headers, data: {} });
		await page.reload();
	};
	await openGame(page, id);
	let dlg = page.getByRole('dialog', { name: /Production at the end of turn/ });
	await unfold(dlg);
	const star = (await dlg.locator('[data-colony] b').first().textContent())!.trim();
	await payFor(dlg, 'sensor_buoys', 15);
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	for (let i = 0; i < 12 && !(await dlg.count()); i++) {
		await next(1);
		await expect(page.getByTestId('status')).toContainText(`Turn ${5 + i}`);
		await page.waitForTimeout(300);
	}
	dlg = page.getByRole('dialog', { name: /Production at the end of turn/ });
	await unfold(dlg);
	await expect(dlg.locator('[data-buoys]').first()).toContainText('10 for 1 EDP');
	const spend = dlg.getByLabel('Sensor buoys EDP', { exact: true }).first();
	await spend.fill('6');
	await expect(dlg.locator('[data-buoys]').first()).toContainText('for 60 buoys');
	await spend.press('ArrowUp');                                               // one whole EDP more
	await expect(spend).toHaveValue('7');
	await expect(dlg.locator('[data-buoys]').first()).toContainText('for 70 buoys');
	await page.screenshot({ path: test.info().outputPath('production.png') });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await next(1);

	// the scouts have filled up; what is left stays in the warehouse
	await page.getByRole('tab', { name: 'Fleets' }).click();
	const scouts = page.locator('[data-fleet-row]').filter({ hasText: /\d scout/ }).first();
	await scouts.locator('button').first().click();
	const box = page.locator('[data-lay]').first();
	await expect(box).toContainText('60 (1 unit, 8 turns); 60 of 60 places taken');
	await box.getByLabel('Fill up at my colonies').uncheck();
	await box.getByLabel('Aboard: 1 unit, 8 turns').fill('8');
	await box.getByLabel('Aboard: 1 unit, 8 turns').blur();
	await expect(box).toContainText('8 (1 unit, 8 turns); 8 of 60 places taken');

	// a line from the home star to a point in empty space
	await box.getByRole('button', { name: 'Lay a line' }).click();
	await expect(page.locator('.lining')).toContainText('Click where the line of buoys starts');
	await page.locator(`[data-star="${star}"]`).click();
	await expect(page.locator('.lining')).toContainText('where the line ends');
	await expect(page.locator('[data-line-start]')).toHaveCount(1);
	const at = (await page.locator(`[data-star="${star}"]`).boundingBox())!;
	await page.mouse.click(at.x + at.width / 2 - 120, at.y + at.height / 2 - 30);
	await expect(box.locator('[data-line]')).toContainText(`Leaves a line from '${star}' to (`);
	await expect(box.locator('[data-line]')).toContainText('one every 2 units');
	await box.getByLabel('Units between buoys').fill('1');
	await box.getByLabel('Units between buoys').blur();
	await expect(page.locator('[data-buoy="planned"]')).toHaveCount(5);
	await expect(box).toContainText('5 buoys of the 8 loaded');
	await page.screenshot({ path: test.info().outputPath('line.png') });
	await next(1);
	await expect(page.locator('[data-buoy="8"]').first()).toBeVisible();
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await page.locator('[data-fleet-row]').filter({ hasText: /\d scout/ }).first().locator('button').first().click();
	await page.screenshot({ path: test.info().outputPath('laid.png') });
	await next(4);
	await expect(page.locator('[data-buoy]')).toHaveCount(5);
	await page.getByRole('tab', { name: 'Colonies' }).click();
	await expect(page.locator('[data-buoy-list]')).toContainText('Sensor buoys in space: 5');
	await expect(page.locator('[data-warehouse]').first()).toContainText('(1 unit, 8 turns)');
	await page.screenshot({ path: test.info().outputPath('colonies.png') });
});

// A conquest takes many turns, so the test puts its results into what the page is told.
test('buoys at one spot, ships of an unknown owner, and reports of people under an occupier', async ({ page, request }) => {
	const id = await newGame(request, 'Reports', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['V_sensor_buoys', 'W_resistance'] }, 3);
	let star = '';
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), c = v.production.colonies[0], [x, y] = v.me.entry;
		star = c.star;
		c.buoy_offer = { per: 10, kinds: [{ kind: '2x8', range: 2, life: 8, size: 2 }, { kind: '1x8', range: 1, life: 8, size: 1 }] };
		c.watch_offer = { now: 2 };
		const other = v.players.find((p: { id: string }) => p.id !== v.me.id).id;
		v.buoys.out = [{ pos: [x + 3, y], left: 5, range: 2 }];
		v.fleets.push({ owner: v.me.id, at: null, pos: [x, y], destination: star, route: [[x - 4, y]], stops: [[x - 3, y], [x - 4, y]], mine: true, id: 'x1', name: 'Layer', ships: { scout: 2 }, buoy_room: 20, aboard: { '1x8': 6, '2x8': 2 } },
			{ owner: other, at: star, pos: null, mine: false, ships: { corvette: 3 }, told: 4 }, { owner: 'neutral', unknown: true, at: null, pos: [x + 2, y], mine: false, ships: { corvette: 4 } });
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
	await dlg.getByLabel('Sensor buoys EDP (2 units, 8 turns)').fill('1');
	await dlg.getByLabel('Sensor buoys EDP (1 unit, 8 turns)').fill('1');
	await dlg.getByLabel('Counter-intelligence EDP').fill('2');
	await expect(dlg.getByTestId('spend')).toContainText('4 out of');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	expect(JSON.stringify(sent.at(-1))).toContain('"buoys":{"2x8":5,"1x8":10},"watch":2');

	await expect(page.locator('[data-buoy="5"] title')).toHaveText('Your sensor buoy: works for 5 more turns');
	await expect(page.getByRole('tabpanel')).toContainText('Unknown owner at');
	await page.locator('[data-fleet="x1"]').click();
	const box = page.locator('[data-lay]').first();
	await expect(box.getByRole('button', { name: 'Lay a line' })).toHaveCount(0);              // (between the stars it takes no such order)
	await box.getByRole('button', { name: 'Leave some at one spot' }).click();
	await box.getByLabel('Buoys to leave').fill('3');
	await box.getByLabel('Kind of buoy').selectOption('1x8');
	await box.getByLabel("Where on this turn's way").fill('50');
	await expect(box).toContainText("after 50% of this turn's way");
	await expect(page.locator('[data-buoy="planned"]')).toHaveCount(1);
	await expect.poll(() => sent.at(-1)).toContainEqual({ type: 'lay_buoy', fleet_id: 'x1', share: 50, count: 3, kind: '1x8' });
	await page.screenshot({ path: test.info().outputPath('spot.png') });
	await page.locator(`[data-star="${star}"]`).click();
	await expect(page.locator('[data-told]').first()).toHaveText('your people here report this; it may be wrong');
});
