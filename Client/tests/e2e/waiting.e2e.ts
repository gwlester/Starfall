import { expect, test } from './fixtures.ts';
import { answer, onAws } from './pretend.ts';
import { asDevUser } from './util.ts';

const shot = (page: import('./fixtures.ts').Page, name: string) => (process.env.SF_SHOTS ? page.screenshot({ path: `${process.env.SF_SHOTS}/${name}.png` }) : null);

test('waiting for a real-time game: the strip, the start, and who was away', async ({ page, request }) => {
	const as = (u: string) => ({ 'X-Dev-User': u });
	const made = await (await request.post('/api/games', { headers: as('player1'), data: { name: 'Fast table', creator_plays: true, auto_start: true,
		seats: [{ kind: 'open' }, { kind: 'open' }], settings: { deadline_minutes: 5, deadline_days: null, opening_purchase: false } } })).json();
	expect(made.ok).toBe(true);
	// player1 made it but has no page open: player2 takes the last seat, player1 loses theirs
	await asDevUser(page, 'player2');
	await page.goto(`/games/${made.id}`);
	await expect(page.getByTestId('stay')).toContainText('stay on the site');
	await page.getByRole('button', { name: 'Take this seat' }).click();
	await expect(page.getByText('One player was not on the site and lost their seat.')).toBeVisible();
	const strip = page.getByTestId('waiting');
	await expect(strip).toContainText('Waiting for Fast table: 1 of 2 seats taken.');
	await expect(page.getByTestId('stay')).toContainText('On the site now: 1 of the 1 who joined.');
	await shot(page, 'waiting');
	// player1 comes back and takes the free seat; player2's page is open, so the game starts
	await page.clock.install();
	await page.reload();
	await expect(strip).toBeVisible();
	const out = await (await request.post(`/api/games/${made.id}/join`, { headers: as('player1'), data: { seat: 0 } })).json();
	expect(out).toEqual({ ok: true, away: 0 });
	await page.clock.runFor(31_000);
	const box = page.getByRole('alert').filter({ hasText: 'Fast table has started!' });
	await expect(box).toBeVisible();
	await expect(page).toHaveTitle('▶ Fast table has started!');
	await expect(strip).toHaveCount(0);
	await expect(page.getByRole('link', { name: 'Play →' })).toBeVisible();                    // the details page followed
	await shot(page, 'started');
	await box.getByRole('link', { name: 'Play now' }).click();
	await expect(page.getByTestId('status')).toContainText('Turn');
	await expect(box).toHaveCount(0);
	await expect(page).toHaveTitle('Sun Barons · Fast table');
});

test('waiting: an idle page stops counting, and a move brings it back', async ({ page }) => {
	await asDevUser(page, 'player2');
	const a: Record<string, Record<string, unknown> | null> = { '/api/here': { waiting: [{ id: 'x', name: 'Slow', seats: 4, taken: 2, auto: false }], started: [] } };
	const asked = await answer(page, a);
	await page.clock.install();
	await page.reload();
	const strip = page.getByTestId('waiting');
	await expect(strip).toContainText('Its creator starts it.');
	a['/api/here'] = null;                                                                    // offline: the strip stays
	await page.clock.runFor(31_000);
	await expect(strip).toBeVisible();
	await page.clock.fastForward(31 * 60_000);
	await expect(strip).toContainText('Are you still there?');
	const n = asked.length;
	await page.clock.runFor(120_000);
	expect(asked.length).toBe(n);
	a['/api/here'] = { waiting: [], started: [{ id: 'x', name: 'Slow' }] };
	await page.keyboard.press('Shift');
	const box = page.getByRole('alert').filter({ hasText: 'Slow has started!' });
	await box.getByRole('button', { name: 'Later' }).click();
	await expect(box).toHaveCount(0);
});

test('without a subscription, real-time games have a list of their own', async ({ page }) => {
	const w = await onAws(page, {});
	const game = (id: string, name: string, more: object) => ({ id, name, creator: 'Sun Barons', status: 'lobby', visibility: 'public', created: 1, seats: [{ seat: 0, kind: 'open' }, { seat: 1, kind: 'open' }],
		settings: {}, map: { id: 'frontier', name: 'The Frontier' }, quick: true, ...more });
	const fast = (id: string, name: string) => game(id, name, { deadline_minutes: 5, settings: { deadline_minutes: 5 }, needs_subscription: true });
	w.answers['/api/games'] = { mine: [], open: [game('a', 'Slow one', { deadline_days: 3, settings: { deadline_days: 3 } }), fast('b', 'Fast one'), fast('c', 'Fast two')], others: [] };
	w.answers['/api/tutorials'] = { lessons: [] };
	await page.goto('/');
	const open = page.locator('#games-open'), need = page.locator('#games-needsub');
	await expect(page.locator('h2.sect').first()).toContainText('Games you need a subscription to join');      // above the other lists
	await expect(open.locator('.card')).toHaveCount(1);
	await expect(need.locator('.card')).toHaveCount(2);
	await expect(page.getByRole('button', { name: 'Games you need a subscription to join (2)' })).toHaveAttribute('aria-expanded', 'true');
	await expect(need.getByRole('link', { name: /See subscriptions/ })).toHaveAttribute('href', '/subscribe');
	await need.getByRole('button', { name: /^Filter/ }).click();
	await need.getByLabel(/name contains/).fill('two');
	await expect(need.locator('.card')).toHaveCount(1);
	await shot(page, 'needsub');
	await page.setViewportSize({ width: 390, height: 844 });
	await shot(page, 'needsub-phone');
	w.me.plan.subscribed = true;                                                              // with one: no such list
	w.answers['/api/games'] = { mine: [], open: [game('b', 'Fast one', { deadline_minutes: 5, needs_subscription: false })], others: [] };
	await page.reload();
	await expect(open.locator('.card')).toHaveCount(1);
	await expect(need).toHaveCount(0);
});
