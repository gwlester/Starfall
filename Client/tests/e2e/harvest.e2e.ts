import { expect, test } from './fixtures.ts';
import { newGame, openGame, unfold } from './util.ts';

// The optional rule Star harvesting. The research takes many turns, so the test puts its results into what the page is told.
test('a colony puts EDP into its swarm, and a complete one dims its star', async ({ page, request }) => {
	const id = await newGame(request, 'Swarms', { scenario: 'space_gamer_2', turns: 100, optional_rules: ['S_harvesting'] }, 3);
	let star = '';
	const sent: Record<string, unknown>[] = [];
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), c = v.production.colonies[0];
		star = c.star;
		c.swarm_offer = { put: 25, most: 35, cost: 30, pieces: 1, parts: 3, earns: 7 };
		c.swarm = 1;
		const own = v.colonies.find((x: { star: string }) => x.star === star);
		own.swarm = 1;
		own.swarm_put = 25;
		v.dim_stars = ['Regulus'];
		await r.fulfill({ response: res, json: v });
	});
	await page.route('**/runs/*/ask/production', async (r) => {
		sent.push(...r.request().postDataJSON().colonies);
		await r.fulfill({ json: { ok: true } });
	});
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ }), row = dlg.locator('[data-swarm]');
	await unfold(dlg);
	await expect(row).toContainText('1 of 3 parts there, 25 EDP put into the next; 30 EDP each, and each earns 7 here');
	await row.getByLabel('Swarm EDP').fill('5');
	await expect(row).toContainText('finishes 1 part');
	await expect(dlg.getByTestId('spend').first()).toContainText('5 out of');
	await page.screenshot({ path: test.info().outputPath('production.png') });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect.poll(() => sent[0]).toMatchObject({ star, swarm: 5 });
	await expect(dlg).toHaveCount(0);
	await expect(page.locator('[data-star="Regulus"] circle[data-swarm]')).toHaveCount(1);
	await expect(page.locator('circle[data-swarm]')).toHaveCount(1);
	await page.locator('[data-star="Regulus"]').click();
	await expect(page.locator('[data-card="Regulus"]')).toContainText('dimmed by a swarm');
	await page.screenshot({ path: test.info().outputPath('map.png') });
	await page.getByRole('tab', { name: 'Colonies' }).click();
	await expect(page.getByRole('tabpanel').filter({ hasText: '25 EDP put into the next part of the swarm' })).toBeVisible();
	await page.getByRole('tab', { name: 'Research' }).click();
	await expect(page.getByRole('heading', { name: 'Star harvesting' })).toBeVisible();
});
