import { expect, test } from './fixtures.ts';
import { newGame, openDemo, openGame } from './util.ts';

// Step 3 of the new client (R40-2, R40-4): fleet orders. Every change saves itself; there is no "Send orders" button.

test('tap a fleet, tap a star, Send here: the move is saved and survives a reload', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();
	await page.locator('[data-star="Barnard"]').click();
	await page.getByRole('button', { name: "Send 'Scouts' here" }).click();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await expect(page.locator('[data-card="Barnard"]')).toContainText("Fleet 'Scouts' is going here.");
	await expect(page.getByText(/Going to 'Barnard'/)).toBeVisible();

	await page.reload();
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();
	await expect(page.getByText(/Going to 'Barnard'/)).toBeVisible();
	await page.getByRole('button', { name: 'Stop here' }).click();
	await expect(page.getByText('Holds where it is.')).toBeVisible();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
});

test('right-click on a star sends the selected fleet there', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await page.locator('[data-star="Scorpii"]').click({ button: 'right' });
	await expect(page.getByRole('status')).toContainText("Fleet 'Corvettes' is going to 'Scorpii'");
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
});

test('a move the rules do not allow is refused with the reason', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();
	// empty space beyond the map's edge
	const box = (await page.locator('.map svg').boundingBox())!;
	await page.mouse.click(box.x + box.width / 2 + 7, box.y + 12, { button: 'right' });
	await expect(page.getByRole('status')).toContainText('destination is off the map');
});

test('orders made offline wait on the device and are sent later', async ({ page }) => {
	await openDemo(page);
	await page.route('**/orders', (r) => r.abort());
	await page.getByRole('button', { name: /Fleet 'Transports'/ }).click();
	await page.locator('[data-star="Hamal"]').click({ button: 'right' });
	await expect(page.getByTestId('save')).toHaveText('Offline: orders wait on this device');
	await page.unroute('**/orders');
	await page.reload();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await page.getByRole('button', { name: /Fleet 'Transports'/ }).click();
	await expect(page.getByText(/Going to 'Hamal'/)).toBeVisible();
});

test('manage fleets: split five transports into a new fleet', async ({ page }) => {
	await openDemo(page);
	await expect(page.locator('[data-fleet-row]')).toHaveCount(3);
	await page.getByRole('button', { name: /Fleet 'Transports'/ }).click();
	await expect(page.getByText('Colonists land only when the fleet is at a star.')).toBeVisible();
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();
	const dlg = page.getByRole('dialog');
	await dlg.getByLabel('Ships to move at a time').fill('5');
	await dlg.getByRole('button', { name: '35 transport' }).click();
	await dlg.locator('[data-col="add"]').click();
	await dlg.getByPlaceholder('New fleet name').fill('Settlers');
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await expect(page.getByRole('status')).toContainText('Fleets reorganized.');
	await expect(page.locator('[data-fleet-row]')).toHaveCount(4);
	await expect(page.getByRole('button', { name: /Fleet 'Settlers'/ })).toContainText('5 transport');
});

test('manage fleets: existing fleets get new names, swapped ones too, along with a split', async ({ page, request }) => {
	await openGame(page, await newGame(request, 'Names', { opening_purchase: false }));
	const card = (name: string) => page.getByRole('button', { name: new RegExp(`Fleet '${name}'`) }), dlg = page.getByRole('dialog', { name: /Manage fleets/ });
	const nameOf = (name: string) => dlg.getByLabel(`Name of fleet '${name}'`);
	const manage = async (name: string) => { await card(name).click(); await page.getByRole('button', { name: 'Manage fleets here…' }).click(); };
	await manage('Corvettes');
	await nameOf('Corvettes').fill('Scouts');
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await expect(dlg.getByRole('alert')).toContainText("You already have a fleet called 'Scouts'.");
	await nameOf('Corvettes').fill('Home guard');
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await expect(page.getByRole('status')).toContainText("Renamed to 'Home guard'.");
	await expect(card('Home guard')).toBeVisible();
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();        // still selected: the two swap names, and a new fleet splits off
	await nameOf('Home guard').fill('Scouts');
	await nameOf('Scouts').fill('Home guard');
	await dlg.locator('[data-col]').filter({ has: page.getByRole('button', { name: /corvette/ }) }).getByRole('button', { name: /corvette/ }).click();
	await dlg.locator('[data-col="add"]').click();
	await dlg.getByLabel('New fleet name').fill('Corvettes');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/names.png` });
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(card('Scouts')).toContainText('corvette');
	await expect(card('Corvettes')).toContainText('1 corvette');
	await expect(card('Home guard')).toContainText('scout');
	await expect(card('Moving')).toHaveCount(0);
	await page.reload();
	await expect(card('Home guard')).toContainText('scout');
});

test("a closed fleet card shows this turn's order, and the map its route, also after saving and a reload", async ({ page }) => {
	await openDemo(page);
	const card = page.locator('[data-fleet-row]').filter({ hasText: "Fleet 'Corvettes'" });
	await card.locator('button.row').click();
	await page.locator('[data-star="Scorpii"]').click({ button: 'right' });
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await expect(card).toContainText(/Going to 'Scorpii' \(\d+ turns?\)/);        // open: said in full
	await expect(card.locator('[data-plan]')).toHaveCount(0);
	await card.locator('button.row').click();                                     // closed: in short
	const plan = card.locator('[data-plan]');
	await expect(plan).toHaveText(/^→ 'Scorpii' \(\d+ turns?\)$/);
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/plan.png` });
	const routes = await page.locator('.route').count();
	expect(routes).toBeGreaterThan(0);
	await page.reload();
	await expect(plan).toHaveText(/^→ 'Scorpii' \(\d+ turns?\)$/);
	await expect(page.locator('.route')).toHaveCount(routes);
	await card.locator('button.row').click();
	await card.getByRole('button', { name: 'Stop here' }).click();
	await card.locator('button.row').click();
	await expect(plan).toHaveText('holds');
});

test('the fleet list can show only the fleets that need orders, or only those that have them', async ({ page, request }) => {
	await openGame(page, await newGame(request, 'Filters', { opening_purchase: false }));
	const rows = page.locator('[data-fleet-row]'), button = (id: string) => page.locator(`[data-filter="${id}"]`);
	const n = await rows.count();
	expect(n).toBeGreaterThan(1);
	await expect(button('all')).toHaveAttribute('aria-pressed', 'true');
	await expect(button('need')).toHaveText(`Need orders (${n})`);
	await button('has').click();
	await expect(page.getByText('No fleet has orders yet.')).toBeVisible();
	await button('need').click();
	await expect(rows).toHaveCount(n);
	const name = (await rows.first().innerText()).split("'")[1], card = rows.filter({ hasText: `'${name}'` });
	await card.locator('button.row').click();
	const near = await page.locator('g.fleet').first().boundingBox(), stars = await page.locator('[data-star]').all();
	const far = await Promise.all(stars.map(async (s) => { const b = (await s.boundingBox())!; return Math.hypot(b.x - near!.x, b.y - near!.y); }));
	await stars[far.indexOf(Math.min(...far))].click({ button: 'right', force: true });
	await expect(button('has')).toHaveText('Has orders (1)');
	await expect(button('need')).toHaveText(`Need orders (${n - 1})`);
	await expect(rows).toHaveCount(n - 1);                                         // it has its order: closed, and off this list
	await expect(card).toHaveCount(0);
	await expect(page.locator('[data-fleet-row].sel')).toHaveCount(0);
	const at = (await page.locator('g[data-fleet]').evaluateAll((all) => all.map((e) => e.getAttribute('data-fleet')))), listed = await rows.evaluateAll((all) => all.map((e) => e.getAttribute('data-fleet-row')));
	const hidden = at.find((id) => !listed.includes(id))!;
	await page.locator(`g[data-fleet="${hidden}"]`).click();                       // picked on the map: shown, with the filter off
	await expect(card).toHaveClass(/sel/);
	await expect(button('all')).toHaveAttribute('aria-pressed', 'true');
	await button('need').click();                                                  // the open one does not fit: closed
	await expect(page.locator('[data-fleet-row].sel')).toHaveCount(0);
	await expect(rows).toHaveCount(n - 1);
	await rows.first().locator('button.row').click();
	await rows.first().getByRole('button', { name: 'Stay here' }).click();
	await expect(rows).toHaveCount(n - 2);
	await button('has').click();
	await rows.filter({ hasText: 'stays here' }).locator('button.row').click();
	await page.locator('[data-fleet-row].sel').getByRole('button', { name: 'Undo' }).click();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/filter.png` });
	await button('has').click();
	await expect(rows).toHaveCount(1);
	await expect(card).toHaveCount(1);
	await page.getByRole('tab', { name: 'Colonies' }).click();
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await expect(button('has')).toHaveAttribute('aria-pressed', 'true');           // remembered between tabs
	await button('all').click();
	await expect(rows).toHaveCount(n);
});

test('ending a turn without any order asks first; fleets told to stay need none; a double click ends one turn only', async ({ page, request }) => {
	await openGame(page, await newGame(request, 'Slips', { opening_purchase: false }));
	const end = page.locator('[data-end]'), status = page.getByTestId('status'), rows = page.locator('[data-fleet-row]'), n = await rows.count();
	const asked: string[] = [];
	let yes = false, ended = 0;
	page.on('dialog', (d) => { asked.push(d.message()); return yes ? d.accept() : d.dismiss(); });
	page.on('request', (r) => { if (r.url().includes('end_turn')) ended++; });
	await end.click();
	expect(asked).toEqual([`You have given no orders this turn, and ${n} fleets could take some. Are you sure you want to end the turn without giving orders?`]);
	expect(ended).toBe(0);

	for (let i = 0; i < n; i++) {                                                  // every fleet stays: nothing is left to ask about
		await rows.nth(i).locator('button.row').click();
		await rows.nth(i).getByRole('button', { name: 'Stay here' }).click();
		await expect(rows.nth(i)).toContainText('Stays here until you send it somewhere.');
	}
	await rows.nth(n - 1).locator('button.row').click();
	await expect(page.locator('[data-plan]')).toHaveText(Array(n).fill('stays here'));
	await expect(page.locator('[data-filter="need"]')).toHaveText('Need orders (0)');
	await page.reload();
	await expect(page.locator('[data-plan]')).toHaveCount(n);
	await end.dblclick();
	await expect(status).toContainText('Turn 2');
	expect(asked).toHaveLength(1);
	expect(ended).toBe(1);
	await expect(page.locator('[data-plan]')).toHaveCount(n);                      // and next turn as well

	await rows.first().locator('button.row').click();
	await rows.first().getByRole('button', { name: 'Undo' }).click();
	yes = true;
	await end.click();                                                             // yes, really
	await expect(status).toContainText('Turn 3');
	expect(asked[1]).toContain('and 1 fleet could take some.');
	expect(ended).toBe(2);
});

for (const [screen, width, height] of [['a computer', 1200, 620], ['a phone', 390, 844]] as const)
	test(`a fleet card that opens scrolls wholly into view on ${screen}`, async ({ page }) => {
		await page.setViewportSize({ width, height });
		await openDemo(page);
		/** How far the open card sticks out of the list, above and below; a card taller than the list may stick out below. */
		const out = () => page.evaluate(() => {
			const c = document.querySelector('[data-fleet-row].sel')!.getBoundingClientRect(), l = document.querySelector('.content')!.getBoundingClientRect();
			return Math.max(0, l.top - c.top, c.height + 12 > l.height ? 0 : c.bottom - l.bottom);
		});
		const rows = page.locator('[data-fleet-row]'), n = await rows.count();
		const scroll = (top: number) => page.locator('.content').evaluate((c, top) => { c.scrollTop = top; }, top);
		// room for the cards to open below the edge, as with many fleets
		await rows.first().evaluate((e) => { (e.parentElement as HTMLElement).style.paddingTop = `${document.querySelector('.content')!.clientHeight - 90}px`; });
		for (const i of [0, n - 1]) {
			await scroll(i ? 9999 : 0);
			await rows.nth(i).locator('button.row').click();
			await expect.poll(out).toBe(0);
		}
		await rows.nth(n - 1).locator('button.row').click();                    // closed again
		await scroll(0);
		await page.locator('g[data-fleet]').first().click({ timeout: 5000 });                 // and opened from the map
		await expect(page.locator('[data-fleet-row].sel')).toHaveCount(1);
		await expect.poll(out).toBe(0);
	});
