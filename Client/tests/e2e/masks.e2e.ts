import { expect, test } from './fixtures.ts';
import { newGame, openGame, unfold } from './util.ts';

// Foresight and deception: masks, and winning over conquered colonies. The research takes many turns, so the test puts its results into what the page is told.
test('a colony wears a mask, and the people of a conquered one are won over', async ({ page, request }) => {
	const id = await newGame(request, 'Masks', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['T_foresight'] }, 3);
	let star = '', enemy = '';
	const made: Record<string, unknown>[] = [], sent: { type: string; stop?: boolean }[][] = [];
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), c = v.production.colonies[0], p = v.players.find((x: { me?: boolean }) => !x.me);
		star = c.star;
		enemy = p.id;
		Object.assign(p, { met: true, side_name: 'Alp', real_name: 'Alp', real_color: '#3ddc84', color: '#3ddc84', race: 'alp', met_turn: 2, met_star: star });
		v.me.techs.push('masks', 'assimilation');
		c.mask_offer = { now: 'weak', cost: 3, kinds: ['weak', 'strong', 'uninhabited'] };
		v.colonies.find((x: { star: string }) => x.star === star).mask = 'weak';
		const planet = { type: 'terran', capacity: 60, mineral_rich: false }, held = { shield: false, population: 40, factories: 0, missile_bases: 0, adv_missile_bases: 0 };
		v.systems = v.systems.filter((s: { name: string }) => s.name !== 'Regulus');
		v.systems.push({ name: 'Regulus', color: 'blue', planets: [0, 1].map((index) => ({ index, ...planet, bonus: 0, settle_as: 'terran', colony: { owner: enemy, ...held, conquered_by: v.me.id } })) });
		v.colonies.push(...[0, 1].map((i) => ({ star: 'Regulus', planet: i, ...planet, ...held, plague: null, founded_turn: 1, due_now: false, next_production: 9, research: {}, status: 'held', other: enemy, ...(i ? { assimilated_in: 7 } : {}) })));
		await r.fulfill({ response: res, json: v });
	});
	await page.route('**/runs/*/ask/production', async (r) => {
		made.push(...r.request().postDataJSON().colonies);
		await r.fulfill({ json: { ok: true } });
	});
	await page.route('**/runs/*/ask/orders', async (r) => {                                    // (the server knows nothing of these colonies)
		if (r.request().method() === 'POST') sent.push(r.request().postDataJSON().orders);
		await r.fulfill({ json: { ok: true } });
	});
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ }), row = dlg.locator('[data-mask]');
	await unfold(dlg);
	await expect(row).toContainText('a mask costs 3 EDP at each production');
	await expect(row.getByLabel('To others it looks')).toHaveValue('weak');
	await expect(dlg.getByTestId('spend').first()).toContainText('3 out of');
	await row.getByLabel('To others it looks').selectOption('uninhabited');
	await row.scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('production.png') });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect.poll(() => made[0]).toMatchObject({ star, mask: 'uninhabited' });

	await page.locator('[data-star="Regulus"]').click();
	const boxes = page.locator('[data-card="Regulus"] [data-assimilate]');
	await expect(boxes).toHaveCount(2);
	await expect(boxes.nth(1)).toContainText('Being won over: 7 more turns.');
	await expect(boxes.nth(1).getByRole('checkbox')).toBeChecked();
	await boxes.nth(0).getByRole('checkbox').check();
	await expect.poll(() => sent.at(-1)?.filter((o) => o.type === 'assimilate')).toEqual([{ type: 'assimilate', star: 'Regulus', planet: 0, stop: false }]);
	await boxes.nth(1).getByRole('checkbox').uncheck();
	await expect.poll(() => sent.at(-1)?.filter((o) => o.type === 'assimilate').length).toBe(2);
	await page.screenshot({ path: test.info().outputPath('card.png') });
	await page.getByRole('tab', { name: 'Colonies' }).click();
	await expect(page.getByRole('tabpanel').filter({ hasText: 'to others it looks weak' })).toContainText('its people are being won over: 7 more turns');
});
