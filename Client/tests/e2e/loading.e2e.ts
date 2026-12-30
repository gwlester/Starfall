import { expect, test } from './fixtures.ts';
import { busy, pretendGame, type Pretend } from './pretend.ts';

const fleets = (p: Pretend, deck: Record<string, number>, post: Record<string, number>) => {
	const f = p.view.fleets[0];
	p.view.fleets = [{ ...f, id: 'c', name: 'Deck', ships: deck, standing: { targeting: 'weakest' } }, { ...f, id: 'b', name: 'Home guard', ships: post }];
};
const moves = (p: Pretend) => p.asked.filter((x) => x.path === 'orders').at(-1)?.body.orders?.filter((o: { type: string }) => o.type === 'move') ?? [];

test('a carrier with room is asked about boats it could take along', async ({ page }) => {
	const p = await pretendGame(page, busy);
	fleets(p, { carrier_1: 1 }, { patrol_boat: 12 });
	await p.open();
	const ask = page.getByRole('alertdialog'), vega = page.locator('[data-star="Regulus"]');
	await page.locator('[data-fleet-row="c"] button').first().click();
	await vega.click({ button: 'right' });
	await expect(ask).toContainText("Fleet 'Deck' has no patrol boats aboard, and room for 10. You have 12 other patrol boats at 'Sabik'.");
	await page.screenshot({ path: test.info().outputPath('ask.png') });
	await ask.getByRole('button', { name: 'Cancel' }).click();
	await expect(ask).toHaveCount(0);
	expect(moves(p)).toEqual([]);
	await vega.click();                                                           // the same from the star's card
	await page.getByRole('button', { name: /Send .*Deck/ }).click();
	const load = ask.getByRole('button', { name: 'Load 10 and send' });
	p.answers.reorganize = { ok: false, errors: [[0, 'no such fleet']] };
	await load.click();
	await expect(ask.getByRole('alert')).toHaveText('no such fleet');
	delete p.answers.reorganize;
	await page.route('**/runs/*/ask/reorganize', async (r) => {
		const orders = r.request().postDataJSON().orders, into = orders.at(-1);
		expect(orders).toMatchObject([{ type: 'split', fleet_id: 'b', ships: { patrol_boat: 10 } }, { type: 'merge', name: 'Deck' }]);
		expect(into.fleet_ids[0]).toBe('c');
		fleets(p, { carrier_1: 1, patrol_boat: 10 }, { patrol_boat: 2 });
		Object.assign(p.view.fleets[0], { id: into.new_id, standing: {} });
		await r.fulfill({ json: { ok: true } });
	});
	await load.click();
	await expect(ask).toHaveCount(0);
	await expect(page.getByRole('status')).toContainText("Fleet 'Deck' is going to 'Regulus'.");
	await expect.poll(() => moves(p)).toEqual([{ type: 'move', fleet_id: p.view.fleets[0].id, destination: 'Regulus' }]);
	expect(p.asked.filter((x) => x.path === 'orders').at(-1)!.body.orders).toContainEqual({ type: 'standing', fleet_id: p.view.fleets[0].id, targeting: 'weakest' });
});

test('partly full: asked too, and sent as it is, once a turn', async ({ page }) => {
	const p = await pretendGame(page, busy);
	fleets(p, { carrier_1: 1, patrol_boat: 4 }, { patrol_boat: 3 });
	await p.open();
	const ask = page.getByRole('alertdialog');
	await page.locator('[data-fleet-row="c"] button').first().click();
	await page.locator('[data-star="Regulus"]').click({ button: 'right' });
	await expect(ask).toContainText('has 4 patrol boats aboard and room for 6 more');
	await expect(ask.getByRole('button', { name: 'Load 3 and send' })).toBeVisible();
	await ask.getByRole('button', { name: 'Send with 4' }).click();
	await expect.poll(() => moves(p)).toEqual([{ type: 'move', fleet_id: 'c', destination: 'Regulus' }]);
	await page.locator('[data-star="Barnard"]').click({ button: 'right' });
	await expect.poll(() => moves(p)).toEqual([{ type: 'move', fleet_id: 'c', destination: 'Barnard' }]);
	await expect(ask).toHaveCount(0);
});

test('no boats there: no question; moving a boat into a carrier offers to fill it', async ({ page }) => {
	const p = await pretendGame(page, busy);
	fleets(p, { carrier_1: 1 }, { corvette: 1 });
	await p.open();
	const ask = page.getByRole('alertdialog');
	await page.locator('[data-fleet-row="c"] button').first().click();
	await page.locator('[data-star="Regulus"]').click({ button: 'right' });
	await expect.poll(() => moves(p).length).toBe(1);
	await expect(ask).toHaveCount(0);
	fleets(p, { carrier_1: 1, patrol_boat: 1 }, { patrol_boat: 12 });
	await page.reload();
	await page.locator('[data-fleet-row="c"] button').first().click();
	await page.locator('[data-manage]').first().click();
	const box = page.getByRole('dialog', { name: /Manage fleets/ }), deck = box.locator('[data-col="c"]'), post = box.locator('[data-col="b"]');
	const move = async () => { await post.locator('.chip').click(); await deck.getByLabel(/^Name of fleet/).click(); };
	await move();
	await expect(ask).toContainText('There is room for 9 more patrol boats, and you are moving 1 of 12.');
	await page.screenshot({ path: test.info().outputPath('fill.png') });
	await ask.getByRole('button', { name: 'Cancel' }).click();
	await expect(deck.locator('[data-boats]')).toContainText('1 of 10');
	await move();
	await ask.getByRole('button', { name: 'Move just 1' }).click();
	await expect(deck.locator('[data-boats]')).toContainText('2 of 10');
	await move();
	await ask.getByRole('button', { name: 'Fill it: move 8' }).click();
	await expect(deck.locator('[data-boats]')).toContainText('10 of 10');
	await expect(post).toContainText('3 patrol boat');
	await move();                                                                 // full: it just moves, as before
	await expect(ask).toHaveCount(0);
	await expect(deck.locator('[data-boats]')).toContainText('11 of 10');
});
