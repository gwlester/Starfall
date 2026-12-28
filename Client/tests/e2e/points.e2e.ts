import { expect, test } from './fixtures.ts';
import { newGame, openGame } from './util.ts';

// Battles by points: how each warship divides its offense and defense, and damaged ships. Damage is put into what the page is told.
test('standing orders divide offense and defense, and a fleet shows its damaged ships', async ({ page, request }) => {
	const id = await newGame(request, 'Points', { scenario: 'space_gamer_2', turns: 100 }, 1);
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json(), f = v.fleets.find((x: { mine: boolean; ships: Record<string, number> }) => x.mine && x.ships.corvette);
		f.damage = { corvette: [{ offense: 1, defense: 0, left: 1, full: 4 }, { offense: 3, defense: 0, left: 3, full: 4 }] };
		await r.fulfill({ response: res, json: v });
	});
	await openGame(page, id);
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await expect(page.locator('[data-hurt]')).toHaveText('2 damaged');
	await page.locator('[data-fleet-row]').filter({ has: page.locator('[data-hurt]') }).locator('button').first().click();
	const box = page.locator('[data-damage]');
	await box.locator('summary').click();
	await expect(box).toContainText('corvette: 1 of 4 points left (1 offense, 0 defense)');
	const own = page.locator('[data-fleet-standing]');
	await own.locator('summary').click();
	await own.getByLabel("Each warship's offense").selectOption('divide');
	await page.screenshot({ path: test.info().outputPath('damage.png') });
	await own.locator('[data-standing-use]').click();
	await expect(own.locator('summary')).toContainText('divide fire evenly over all');
	await page.getByRole('tab', { name: /More/ }).click();
	await page.getByText('Standing orders', { exact: true }).first().click();
	await page.getByLabel("Each warship's defense").last().selectOption('even');
	await page.screenshot({ path: test.info().outputPath('standing.png') });
	const saved = page.waitForRequest((r) => r.url().includes('/ask/orders') && r.method() === 'POST' && JSON.stringify(r.postDataJSON()).includes('"defense":"even"'));
	await page.locator('[data-standing-use]').last().click();
	await saved;
	await expect(page.getByTestId('save')).toContainText('saved');
	await page.unrouteAll({ behavior: 'ignoreErrors' });       // (the page may be asking for its view just now)
});
