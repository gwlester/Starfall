import { expect, test } from './fixtures.ts';
import { newGame, openGame, payFor, unfold } from './util.ts';

// Step 4 of the new client (R40-2): production and the opening purchase.

test('the opening purchase is bought before turn 1', async ({ page, request }) => {
	const id = await newGame(request, 'Opening', { scenario: 'standard' });
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: 'Opening purchase' });
	await expect(dlg).toBeVisible();
	await dlg.getByLabel('Scouts').fill('3');
	await dlg.getByLabel('Corvettes').fill('9');                                  // 25 EDP, 8 for the scouts: two at most
	await expect(dlg.getByLabel('Corvettes')).toHaveValue('2');
	await expect(dlg.getByTestId('opening-total')).toHaveText(/Spending 24 of 25/);
	await dlg.getByLabel('Corvettes').fill('1');
	await expect(dlg.getByTestId('opening-total')).toHaveText(/Spending 16 of/);
	await dlg.getByRole('button', { name: 'Buy' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByRole('status')).toContainText('Purchase made.');
});

test('production opens by itself when due, adds up the EDP, and is submitted', async ({ page, request }) => {
	const id = await newGame(request, 'Production', { scenario: 'space_gamer_2' }, 3);
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await expect(dlg).toBeVisible();
	await expect(dlg.locator('details.fold[open]')).toHaveCount(1);               // the only colony; its sections are closed
	await expect(dlg.getByTestId('allotted')).toHaveText('0 out of 48 allocated');
	await unfold(dlg);
	await dlg.getByLabel('Factories').fill('5');
	await dlg.getByLabel('Scouts').fill('3');
	await expect(dlg.getByTestId('spend')).toHaveText('28 out of 48 allocated');
	await dlg.getByLabel('Corvettes').fill('9');
	await expect(dlg.getByLabel('Corvettes')).toHaveValue('2');                   // no more than can be paid
	await expect(dlg.getByTestId('spend')).toHaveText('44 out of 48 allocated');
	await expect(dlg.locator('[data-fold^="hardware"] > summary')).toContainText('3 scouts, 2 corvettes, 5 factories: 44 EDP');
	await expect(dlg.locator('[data-tech].locked').first()).toContainText('locked: needs');            // the whole path is there
	await expect(dlg.locator('[data-tech="speed_3"]')).toContainText('owned');
	await expect(dlg.locator('[data-tech].locked input, [data-tech].owned input')).toHaveCount(0);
	const research = dlg.getByLabel('EDP for speed 4');
	await dlg.locator('[data-tech="speed_4"] > summary').click();
	await research.focus();
	for (let i = 0; i < 7; i++) await page.keyboard.press('ArrowUp');             // the spinner stops at the 4 that are left
	await expect(research).toHaveValue('4');
	await research.fill('44');
	await expect(research).toHaveValue('4');
	await expect(dlg.getByTestId('spend')).toHaveText('48 out of 48 allocated');
	await dlg.getByLabel('Emigrants (millions)').fill('5');
	await expect(dlg.getByLabel('Emigrants (millions)')).toHaveValue('0');
	await research.fill('0');
	const said: string[] = [];
	let yes = false;
	page.on('dialog', (d) => { said.push(d.message()); return yes ? d.accept() : d.dismiss(); });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect.poll(() => said).toEqual(['4 EDP will be lost. Submit anyway?']);
	await expect(dlg).toBeVisible();
	yes = true;
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByTestId('production')).toContainText('submitted');
	await expect(page.getByTestId('production')).toContainText('3 scout, 2 corvette, 5 factory (44 of 48 EDP)');

	// it does not open by itself again this turn
	await page.reload();
	await expect(page.getByTestId('production')).toBeVisible();
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('a colony splits its research between technologies', async ({ page, request }) => {
	const id = await newGame(request, 'Split research', { scenario: 'space_gamer_2', optional_rules: ['F_research_cap'] }, 3);
	const paid: Record<string, number>[] = [];
	page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith('/ask/production')) paid.push(r.postDataJSON().colonies[0].research); });
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await unfold(dlg);
	const one = dlg.getByLabel('EDP for speed 4');
	await payFor(dlg, 'speed_4', 25);
	await dlg.locator('[data-tech="speed_4"]').getByRole('button', { name: 'Max' }).click();           // what it needs, not all there is; or the rule's limit
	const top = +(await one.inputValue());
	expect(top).toBeGreaterThan(20);
	expect(top).toBeLessThanOrEqual(30);
	await one.fill('25');
	const other = (await dlg.locator('[data-tech].available:not([data-tech="speed_4"])').first().getAttribute('data-tech'))!;
	await payFor(dlg, other, 5);
	const two = dlg.locator(`[data-tech="${other}"]`).getByRole('spinbutton');
	await expect(dlg.getByTestId('spend')).toHaveText(/^30 out of/);
	await two.fill('99');                                                         // no more than the rules allow for all of them together (rule F)
	const most = +(await two.inputValue());
	expect(most).toBeGreaterThan(0);
	await one.fill('0');
	await two.fill('5');
	await one.fill('25');
	await dlg.locator('[data-research]').scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('split.png') });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	expect(paid).toEqual([{ speed_4: 25, [other]: 5 }]);
	const box = page.getByTestId('production');
	await expect(box).toContainText('25 EDP to speed 4, 5 EDP to');
	await expect(dlg).toHaveCount(0);
	await box.getByRole('button').first().click();                                // both are there again to change
	await expect(one).toHaveValue('25');
	await expect(two).toHaveValue('5');
	await two.fill('99');
	await dlg.getByRole('button', { name: 'Submit production' }).click();         // the most the page allows is accepted
	await expect(dlg).toHaveCount(0);
	expect(paid[1]).toEqual({ speed_4: 25, [other]: most });
	await box.getByRole('button').first().click();
	await one.fill('0');                                                          // the first one goes, the other stays
	await expect(two).toHaveValue(String(most));
	await two.fill('5');
	await one.fill('25');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await request.post(`/api/g/${id}/force_turn`, { headers: { 'X-Dev-User': 'player1' }, data: {} });
	await page.reload();
	await expect(page.getByTestId('status')).toContainText('Turn 5');
	await page.getByRole('tab', { name: 'Research' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText(/25 of 30|25\/30/);
	await expect(panel).toContainText(/\b5 of |\b5\/\d/);
	await page.screenshot({ path: test.info().outputPath('after.png') });
});

test('the production window steps aside for a look at the map, and points are found by their coordinates', async ({ page, request }) => {
	const id = await newGame(request, 'Look', { scenario: 'space_gamer_2' }, 3);
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ }), ping = page.locator('[data-ping]');
	await page.waitForTimeout(300);
	await page.screenshot({ path: test.info().outputPath('closed.png') });
	await unfold(dlg);
	await dlg.getByLabel('Scouts').fill('2');
	await page.screenshot({ path: test.info().outputPath('open.png') });
	const star = (await dlg.locator('[data-colony]').getAttribute('data-colony'))!.split('#')[0];
	await dlg.getByRole('button', { name: `Show ${star} on the map` }).click();
	await expect(dlg).toBeHidden();
	const at = async () => {
		const a = (await ping.locator('path').boundingBox())!, b = (await page.locator(`[data-star="${star}"] circle`).first().boundingBox())!;
		return Math.hypot(a.x + a.width / 2 - b.x - b.width / 2, a.y + a.height / 2 - b.y - b.height / 2);
	};
	expect(await at()).toBeLessThan(3);
	await page.getByRole('button', { name: 'Zoom in' }).click();                  // the map can be used
	expect(await at()).toBeLessThan(3);
	await page.screenshot({ path: test.info().outputPath('peek.png') });
	await page.locator('[data-end]').click();                                     // but the turn does not end behind the window's back
	await expect(page.getByRole('status').filter({ hasText: 'still open' })).toBeVisible();
	await page.getByRole('button', { name: 'Back to production' }).click();
	await expect(dlg.getByLabel('Scouts')).toHaveValue('2');                      // as it was left
	await expect(ping).toHaveCount(0);
	await dlg.getByRole('button', { name: 'Close' }).click();

	// a point, typed as the game writes it
	const find = page.getByRole('button', { name: 'Find a point' }), box = page.getByLabel('Coordinates');
	await find.click();
	await box.fill('nowhere');
	await box.press('Enter');
	await expect(page.getByRole('alert')).toContainText('Type two numbers');
	await box.fill('99, 99');
	await box.press('Enter');
	await expect(page.getByRole('alert')).toContainText('off the map');
	await page.screenshot({ path: test.info().outputPath('find.png') });
	await page.getByRole('tab', { name: 'Stars' }).click();
	const row = page.locator(`[data-star-row="${star}"]`), where = /\(.*?\)/.exec((await row.textContent())!)![0];
	await box.fill(where);
	await page.getByRole('button', { name: 'Show', exact: true }).click();
	await expect(ping).toHaveCount(1);
	expect(await at()).toBeLessThan(8);                                           // (the coordinates are rounded)
	for (let i = 0; i < 5; i++) await page.getByRole('button', { name: 'Zoom in' }).click();
	await find.click();                                                           // now out of sight: the map moves there
	await page.getByRole('button', { name: 'Show', exact: true }).click();
	const p = (await ping.locator('path').boundingBox())!, m = (await page.getByRole('application', { name: 'Star map' }).boundingBox())!;
	expect(p.x > m.x && p.x < m.x + m.width && p.y > m.y && p.y < m.y + m.height).toBe(true);
	await page.screenshot({ path: test.info().outputPath('ping.png') });
	await find.click();
	await page.getByRole('button', { name: 'Clear' }).click();
	await expect(ping).toHaveCount(0);

	// on a phone the panels make room
	await page.setViewportSize({ width: 390, height: 844 });
	await page.getByTestId('production').getByRole('button').click();
	await page.waitForTimeout(300);
	await page.screenshot({ path: test.info().outputPath('phone.png') });
	await dlg.getByRole('button', { name: `Show ${star} on the map` }).click();
	await expect(page.locator('aside.sheet')).toHaveClass(/min/);
	await page.waitForTimeout(400);
	await page.screenshot({ path: test.info().outputPath('phonepeek.png') });
	await page.getByRole('button', { name: 'Back to production' }).click();
	await expect(page.locator('aside.sheet')).toHaveClass(/half/);
});

test('the production window is dragged by its title, and the map under it can be used', async ({ page, request }) => {
	const id = await newGame(request, 'Drag', { scenario: 'space_gamer_2' }, 3);
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ }), head = dlg.locator('[data-move]');
	const box = async () => (await dlg.boundingBox())!;
	const drag = async (dx: number, dy: number) => {
		const h = (await head.boundingBox())!, x = Math.max(h.x, 0) + 60, y = h.y + 20;
		await page.mouse.move(x, y);
		await page.mouse.down();
		await page.mouse.move(x + dx / 2, y + dy / 2);
		await page.mouse.move(x + dx, y + dy);
		await page.mouse.up();
	};
	await unfold(dlg);
	await dlg.getByLabel('Scouts').fill('2');
	const was = await box();
	await drag(150, 200);
	const now = await box();
	expect(Math.abs(now.x - was.x - 150)).toBeLessThan(2);
	expect(Math.abs(now.y - was.y - 200)).toBeLessThan(2);
	await page.screenshot({ path: test.info().outputPath('moved.png') });
	await drag(0, 3000);                                                          // never out of reach
	expect((await box()).y).toBeLessThan(page.viewportSize()!.height - 40);
	const star = page.locator('[data-star] circle').first(), before = (await star.boundingBox())!;
	const m = (await page.getByRole('application', { name: 'Star map' }).boundingBox())!;
	await page.mouse.move(m.x + m.width / 2, m.y + m.height / 2);
	await page.mouse.wheel(0, -300);                                              // the map can be used, and the window stays
	await expect.poll(async () => (await star.boundingBox())!.x).not.toBe(before.x);
	await expect(dlg).toBeVisible();
	await page.locator('[data-end]').click();                                     // but the turn does not end behind it
	await expect(page.getByRole('status').filter({ hasText: 'still open' })).toBeVisible();
	const low = await box();
	await dlg.getByRole('button', { name: 'Move this window' }).press('ArrowUp');
	expect(Math.abs((await box()).y - low.y + 40)).toBeLessThan(2);
	await dlg.getByRole('button', { name: 'Put back' }).click();
	expect(Math.abs((await box()).y - was.y)).toBeLessThan(2);
	await expect(dlg.getByLabel('Scouts')).toHaveValue('2');                      // the plan is kept

	await page.setViewportSize({ width: 390, height: 844 });                      // on a phone too
	await drag(0, 400);
	await expect.poll(async () => (await box()).y).toBeGreaterThan(300);
	await page.screenshot({ path: test.info().outputPath('movedphone.png') });
	await dlg.getByRole('button', { name: 'Put back' }).click();
	await dlg.getByRole('button', { name: 'Close' }).click();
	await expect(dlg).toBeHidden();
});

test('a production plan is saved without submitting it, and opened again', async ({ page, request }) => {
	const id = await newGame(request, 'Save', { scenario: 'space_gamer_2' }, 3);
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ }), box = page.getByTestId('production'), scouts = dlg.getByLabel('Scouts');
	const again = async () => { await box.getByRole('button', { name: 'Continue production…' }).click(); await unfold(dlg); };
	await unfold(dlg);
	await expect(dlg.getByRole('button', { name: 'Close', exact: true })).toBeVisible();       // nothing to save yet
	await scouts.fill('2');
	await expect(dlg.locator('[data-unsent]')).toContainText('only submitted production counts');
	await dlg.locator('[data-unsent]').scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('unsent.png') });
	await dlg.getByRole('button', { name: 'Save and close' }).click();
	await expect(box).toContainText('saved, but not submitted yet');
	await expect(box).toContainText('2 scout');
	await page.screenshot({ path: test.info().outputPath('saved.png') });
	await again();
	await expect(scouts).toHaveValue('2');
	await scouts.fill('4');
	await page.reload();                                                          // kept as it is typed
	await again();
	await expect(scouts).toHaveValue('4');
	await dlg.getByRole('button', { name: 'Save and close' }).click();

	const ask = async (text: string) => {                                         // ending the turn says so
		const seen = page.waitForEvent('dialog').then(async (d) => { const m = d.message(); await d.dismiss(); return m; });
		await page.locator('[data-end]').click();
		expect(await seen).toContain(text);
	};
	await ask('The production you saved is not submitted');
	await again();
	page.once('dialog', (d) => d.accept());                                       // EDP would be lost
	await dlg.locator('[data-submit-production]').click();
	await expect(dlg).toBeHidden();
	await expect(box).toContainText('submitted; you can change it');
	await expect(box).not.toContainText('not submitted');

	await box.getByRole('button', { name: 'Change production…' }).click();        // changed after submitting
	await unfold(dlg);
	await expect(scouts).toHaveValue('4');
	await scouts.fill('1');
	await dlg.getByRole('button', { name: 'Save and close' }).click();
	await expect(box).toContainText('Your later changes are saved, but not submitted');
	await expect(box).toContainText('4 scout');
	await ask('What you submitted before counts');
	await again();
	await expect(scouts).toHaveValue('1');
	page.once('dialog', (d) => d.accept());
	await dlg.getByRole('button', { name: 'Discard changes' }).click();
	await expect(scouts).toHaveValue('4');
	await dlg.getByRole('button', { name: 'Close', exact: true }).click();
	await expect(box).not.toContainText('later changes');
});
