import { expect, test } from './fixtures.ts';
import { onAws } from './pretend.ts';
import { asDevUser, openGame, newGame } from './util.ts';

// Every folding section starts closed, on every page; what was opened stays open on this device.
test.use({ folded: true });

test('Games page: all boxes start closed, and an opened one is remembered', async ({ page }) => {
	await asDevUser(page, 'player3');
	const folds = page.locator('button.fold');
	await expect(folds).toHaveCount(3);
	for (const f of await folds.all()) await expect(f).toHaveAttribute('aria-expanded', 'false');
	await expect(page.locator('details.learn')).not.toHaveAttribute('open', '');
	const mine = page.getByRole('button', { name: /Your games \(/ });
	await expect(page.locator('#games-mine')).toBeHidden();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/folded-games.png` });
	await mine.click();
	await page.locator('details.learn > summary').click();
	await expect(page.locator('#games-mine')).toBeVisible();
	await expect.poll(() => page.evaluate(() => localStorage.getItem('starfall.lobby.open'))).toContain('learn');      // (the browser tells of an opened box a moment later)
	await page.reload();
	await expect(mine).toHaveAttribute('aria-expanded', 'true');
	await expect(page.locator('details.learn')).toHaveAttribute('open', '');
	await expect(page.locator('#games-open')).toBeHidden();
	await mine.click();
	await page.reload();
	await expect(mine).toHaveAttribute('aria-expanded', 'false');
});

test('without a subscription: closed too; a guest finds the lessons open', async ({ page }) => {
	const w = await onAws(page, {});
	w.answers['/api/games'] = { mine: [], open: [], others: [] };
	w.answers['/api/tutorials'] = { lessons: [{ id: 'basics', name: 'Basics', blurb: 'b', done: false, game: null }] };
	await page.goto('/');
	await expect(page.getByRole('button', { name: /Games you need a subscription to join/ })).toHaveAttribute('aria-expanded', 'false');
	w.me.user.guest = true;
	await page.reload();
	const learn = page.locator('details.learn');
	await expect(learn).toBeVisible();
	await expect(learn).toHaveAttribute('open', '');
	await expect(page.locator('[data-lesson="basics"]').getByRole('button', { name: 'Start' })).toBeVisible();
});

test('Your games says how many wait on my move, closed or open', async ({ page }) => {
	const w = await onAws(page, {});
	const game = (id: string, more: object) => ({ id, name: id, creator: 'ann', status: 'running', visibility: 'public', created: 1, me: 'p1', seats: [], settings: {}, ...more });
	const games = (mine: object[]) => { w.answers['/api/games'] = { mine, open: [], others: [] }; };
	games([game('a', { my_move: true }), game('b', { my_move: true }), game('c', { my_move: false })]);
	w.answers['/api/tutorials'] = { lessons: [] };
	await page.goto('/');
	const note = page.getByTestId('my-moves');
	await expect(note).toHaveText('2 games waiting on your move');
	await expect(page.locator('#games-mine')).toBeHidden();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/moves.png` });
	await page.getByRole('button', { name: /Your games \(3\)/ }).click();
	await expect(page.locator('#games-mine')).toBeVisible();
	await expect(note).toBeVisible();
	await page.setViewportSize({ width: 390, height: 844 });
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/moves-phone.png` });
	games([game('a', { my_move: true })]);
	await page.reload();
	await expect(note).toHaveText('1 game waiting on your move');
	games([game('c', { my_move: false })]);
	await page.reload();
	await expect(page.getByRole('button', { name: /Your games \(1\)/ })).toBeVisible();
	await expect(note).toHaveCount(0);
});

test('Admin, Help and the History panel: all closed at first', async ({ page, request }) => {
	await asDevUser(page, 'player3');
	for (const [path, count] of [['/admin', 8], ['/help', 1]] as const) {
		await page.goto(path);
		const boxes = page.locator('main details');
		await expect.poll(() => boxes.count()).toBeGreaterThanOrEqual(count);
		await expect(page.locator('main details[open]')).toHaveCount(0);
		if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/folded${path.replace('/', '-')}.png` });
	}
	const id = await newGame(request, 'Folded history', { opening_purchase: false }, 2);
	await openGame(page, id);
	await page.getByRole('tab', { name: 'History' }).click();
	const turns = page.locator('details.turn');
	await expect(turns).toHaveCount(2);
	await expect(page.locator('details.turn[open]')).toHaveCount(0);
	await turns.first().locator('summary').click();
	await expect(turns.first()).toHaveAttribute('open', '');
});
