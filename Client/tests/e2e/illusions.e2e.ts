import { expect, test } from './fixtures.ts';
import { newGame, openGame, unfold } from './util.ts';

// Foresight and deception: fleets and colonies that do not exist. The research takes many turns, so the test puts its results into what the page is told.
test('illusions are made at production, sent around and ended', async ({ page, request }) => {
	const id = await newGame(request, 'Illusions', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['T_foresight'] }, 3);
	let star = '', fleet = '';
	const made: Record<string, unknown>[] = [], sent: { type: string }[][] = [];
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), c = v.production.colonies[0], f = v.fleets.find((x: { mine: boolean; at: string }) => x.mine && x.at);
		star = c.star;
		fleet = f.id;
		f.phantom = true;
		v.me.techs.push('illusions');
		c.illusion_offer = { cost: 10, left: 2, most: 10, ships: ['scout', 'corvette'], looks: ['weak', 'strong'] };
		v.systems = v.systems.filter((s: { name: string }) => s.name !== 'Regulus');
		v.systems.push({ name: 'Regulus', color: 'blue', planets: [0, 1].map((index) => ({ index, type: 'terran', capacity: 60, mineral_rich: false, bonus: 0, settle_as: 'terran', colony: null })) });
		v.foresight.illusions = { most: 4, used: 2, colonies: [{ star: 'Regulus', planet: 0, look: 'strong' }], places: [{ star: 'Regulus', planet: 1 }] };
		await r.fulfill({ response: res, json: v });
	});
	await page.route('**/runs/*/ask/production', async (r) => {
		made.push(...r.request().postDataJSON().colonies);
		await r.fulfill({ json: { ok: true } });
	});
	await page.route('**/runs/*/ask/orders', async (r) => {                                    // (the server knows of no illusions)
		if (r.request().method() === 'POST') sent.push(r.request().postDataJSON().orders);
		await r.fulfill({ json: { ok: true } });
	});
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ }), box = dlg.locator('[data-illusions]');
	await unfold(dlg);
	await expect(box).toContainText('10 EDP each; 2 more possible');
	await box.getByLabel('Ships shown').fill('7');
	await box.getByRole('button', { name: 'Add' }).click();
	await expect(box).toContainText('Illusion of a fleet of 7 corvette');
	await box.getByLabel('Illusion of').selectOption('star:Regulus:1');
	await box.getByLabel('How the colony looks').selectOption('weak');
	await box.scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('production.png') });
	await box.getByRole('button', { name: 'Add' }).click();
	await expect(box).toContainText('Illusion of a colony at Regulus planet 2 that looks weak');
	await expect(box.getByRole('button', { name: 'Add' })).toHaveCount(0);                     // (no more than two)
	await expect(dlg.getByTestId('spend').first()).toContainText('20 out of');
	await box.getByRole('button', { name: 'Remove' }).first().click();
	await expect(box).toContainText('1 more possible');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect.poll(() => made[0]).toMatchObject({ star, illusions: [{ star: 'Regulus', planet: 1, look: 'weak' }] });

	const row = page.locator(`[data-fleet-row="${fleet}"]`);
	await expect(row.locator('span[data-phantom]')).toHaveText('illusion');
	await row.locator('button.row').click();
	await expect(row.locator('[data-manage]')).toHaveCount(0);
	await row.getByLabel('End it this turn').check();
	await page.locator('[data-star="Regulus"]').click();
	const card = page.locator('[data-card="Regulus"] [data-ghost]');
	await expect(card).toContainText('others see a colony of yours that looks strong');
	await card.getByLabel('End it this turn').check();
	await expect.poll(() => sent.at(-1)?.filter((o) => o.type === 'dispel')).toEqual([{ type: 'dispel', fleet_id: fleet }, { type: 'dispel', star: 'Regulus', planet: 0 }]);
	await page.screenshot({ path: test.info().outputPath('card.png') });
	await page.getByRole('tab', { name: 'Colonies' }).click();
	await expect(page.getByRole('tabpanel').locator('[data-illusions]')).toContainText('2 of 4, fleets and colonies together');
});
