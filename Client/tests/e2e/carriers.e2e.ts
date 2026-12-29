import { expect, test } from './fixtures.ts';
import { newGame, openGame, unfold } from './util.ts';

// Optional rules Boats and carriers, and Star harvesting's habitats. The research takes many turns, so the test puts its results into what the page is told.
test('carriers show their room, boats are split off, and a habitat ship is unfolded and settled', async ({ page, request }) => {
	const id = await newGame(request, 'Carriers', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['U_carriers', 'S_harvesting'] }, 3);
	let star = '';
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), c = v.production.colonies[0];
		star = c.star;
		v.production.techs.push('carrier_1_tech', 'orbital_habitats');
		v.me.techs.push('carrier_1_tech', 'orbital_habitats');
		const at = { owner: v.me.id, at: star, pos: v.me.entry, destination: null, route: [], stops: [], mine: true };
		v.fleets.push({ ...at, id: 'x1', name: 'Deck', ships: { carrier_1: 1, patrol_boat: 11 } }, { ...at, id: 'x2', name: 'Ring', ships: { habitat_ship: 1 } }, { ...at, id: 'x3', name: 'Settlers', ships: { transport: 4 } });
		v.systems.find((s: { name: string }) => s.name === star).planets.push({ index: 9, type: 'habitat', capacity: 20, mineral_rich: false, bonus: 0, settle_as: 'habitat', colony: null });
		await r.fulfill({ response: res, json: v });
	});
	const sent: { type: string }[][] = [];
	await page.route('**/runs/*/ask/{orders,production}', async (r) => {                       // (the server knows of none of these)
		if (r.request().method() === 'POST' && r.request().postDataJSON().orders) sent.push(r.request().postDataJSON().orders);
		await r.fulfill({ json: { ok: true } });
	});
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await unfold(dlg);
	await expect(dlg).toContainText('Carriers I');
	await expect(dlg).toContainText('12 EDP each, room for 10 patrol boats');
	await expect(dlg).toContainText('Habitat ships');
	await expect(dlg).toContainText('Patrol boats (cannot leave)');
	await page.screenshot({ path: test.info().outputPath('production.png') });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await page.getByRole('tab', { name: 'Fleets' }).click();
	const card = (n: string) => page.getByRole('tabpanel').getByText(n, { exact: false }).first();
	await card('Deck').click();
	await expect(page.locator('[data-boats]')).toContainText('11 of 10 places for patrol boats taken. Boats without a place on a carrier cannot leave');
	await page.screenshot({ path: test.info().outputPath('carrier.png') });
	await page.locator('[data-manage]').first().click();
	const box = page.getByRole('dialog', { name: /Manage fleets/ }), deck = box.locator('[data-col="x1"]');
	await deck.getByText('patrol boat').first().click();
	await box.locator('[data-col="add"]').click();
	await expect(deck.locator('[data-boats]')).toHaveText('10 of 10 places for patrol boats taken.');
	await page.screenshot({ path: test.info().outputPath('manage.png') });
	await box.getByRole('button', { name: 'Cancel' }).click();
	await card('Ring').click();
	await page.locator('[data-unfold]').getByRole('checkbox').check();
	await page.screenshot({ path: test.info().outputPath('unfold.png') });
	await card('Settlers').click();
	await expect(page.getByText('unfolds a habitat').first()).toBeVisible();
	await page.getByLabel('Where to land').selectOption({ label: 'The new habitat, once it is unfolded' });
	await page.locator('[data-colonize]').getByRole('button', { name: 'Colonize' }).click();
	await expect(page.locator('[data-colonize]')).toContainText('land 4 on the new habitat');
	await expect.poll(() => sent.at(-1)).toEqual([{ type: 'debark', fleet_id: 'x3', count: 4, planet: null, want: 'habitat' }, { type: 'unfold', fleet_id: 'x2' }]);
	await page.locator(`[data-star="${star}"]`).click();
	await page.screenshot({ path: test.info().outputPath('star.png') });
});

test('boats that cannot leave are on the star card, not among the fleets', async ({ page, request }) => {
	const id = await newGame(request, 'Boats', { scenario: 'space_gamer_2', turns: 100 }, 3);
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await unfold(dlg);
	const star = (await dlg.locator('[data-colony] b').first().textContent())!.trim();
	await dlg.getByLabel('Patrol boats (cannot leave)').fill('3');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await request.post(`/api/g/${id}/force_turn`, { headers: { 'X-Dev-User': 'player1' }, data: {} });
	await page.reload();
	await expect(page.getByTestId('status')).toContainText('Turn 5');
	await page.getByRole('tab', { name: 'Fleets' }).click();
	const rows = page.locator('[data-fleet-row]'), panel = page.getByRole('tabpanel');
	await expect(panel.locator('[data-filter="all"]')).toHaveText(`All (${await rows.count()})`);
	await expect(rows.filter({ hasText: 'patrol boat' })).toHaveCount(0);
	await page.locator(`[data-star="${star}"]`).click({ force: true });
	const post = page.getByTestId('stationed');
	await expect(post).toContainText('3 patrol boat');
	await expect(page.getByTestId('ships-here')).not.toContainText('patrol boat');
	await expect(page.locator('g.fleet[data-post-mark]')).toHaveCount(1);
	const boats = (await post.locator('[data-post]').getAttribute('data-post'))!;
	await page.screenshot({ path: test.info().outputPath('card.png') });
	await page.getByRole('button', { name: 'Close' }).first().click();
	await page.locator(`[data-fleet="${boats}"]`).click();                         // its mark on the map opens the star
	await expect(post).toBeVisible();
	await expect(page.locator('[data-fleet-row] [aria-pressed="true"]')).toHaveCount(0);
	await post.getByRole('button', { name: 'Manage fleets here…' }).click();        // to split them, or to put them on a carrier
	const box = page.getByRole('dialog', { name: /Manage fleets/ });
	await box.locator(`[data-col="${boats}"]`).locator('.chip').click();
	await box.locator('[data-col="add"]').click();
	await box.getByRole('button', { name: 'Apply now' }).click();
	await expect(box).toHaveCount(0);
	await expect(post.locator('[data-post]')).toHaveCount(2);
	await expect(rows.filter({ hasText: 'patrol boat' })).toHaveCount(0);
	await page.setViewportSize({ width: 390, height: 844 });
	await expect(post).toBeVisible();
	await page.screenshot({ path: test.info().outputPath('cardphone.png') });
});
