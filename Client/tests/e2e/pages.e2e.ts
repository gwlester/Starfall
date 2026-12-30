import { expect, test } from './fixtures.ts';
import { answer, onAws } from './pretend.ts';
import { asDevUser } from './util.ts';

// The site's pages when things go wrong, are empty, or are rare: refusals, second thoughts, no server.
test.beforeEach(({ page }) => void page.on('pageerror', (e) => { throw e; }));

/** Answers the browser's questions in turn: true (yes), a text (typed in), false (cancel). */
function dialogs(page: import('@playwright/test').Page, ...replies: (boolean | string)[]) {
	const said: string[] = [];
	page.on('dialog', (d) => {
		said.push(d.message());
		const r = replies.shift() ?? true;
		return r === false ? d.dismiss() : d.accept(typeof r === 'string' ? r : undefined);
	});
	return said;
}
const now = Date.now() / 1000;

test('admin: passwords, ending games and reviews, with second thoughts and refusals', async ({ page }) => {
	const m = (id: string, more = {}) => ({ id, name: `Map ${id}`, owner: 'player1', author_display: null, stars: 20, max_players: 3, pictures: 2, description: 'small', ...more });
	const a: Record<string, object> = {
		'/api/admin/games': { games: [{ id: 'g1', name: 'Long war', creator: 'player1', turn: 9, turns: null, players: ['player1'], started: now, last_turn_at: null }, { id: 'g2', name: 'Short', creator: 'x', turn: 1, turns: 44, players: [], started: now, last_turn_at: now }],
			waiting: [{ id: 'aa', name: 'Slow start', creator: 'player1', created: now, quick: false, public: false, players: ['Ann'], ais: 2, free: 1, delete_at: now + 9999 },
				{ id: 'bb', name: 'Quick game for 2', creator: 'starfall', created: now, quick: true, public: true, players: [], ais: 0, free: 2, delete_at: now + 9999 }] },
		'/api/admin/games/g1/end': { ok: true }, '/api/games/aa/delete': { ok: true }, '/api/games/bb/delete': { error: 'no such game' },
		'/api/admin/maps': { pending: [m('a'), m('b', { author_display: 'Ann', description: '' })], public: [m('c')] },
		'/api/admin/maps/a/review': { ok: true, status: 'public' }, '/api/admin/maps/b/review': { ok: true, status: 'rejected' }, '/api/admin/maps/c/review': { error: 'gone' },
		'/api/admin/themes': { pending: [m('a'), m('b', { author_display: 'Ann', description: '' })], public: [m('c'), m('d', { author_display: 'Dee' })] },
		'/api/admin/themes/a/review': { ok: true, status: 'public' }, '/api/admin/themes/b/review': { ok: true, status: 'rejected' }, '/api/admin/themes/c/review': { error: 'gone' },
		'/api/admin/users/player2/reset': { ok: true, password: 'new-one' }
	};
	await asDevUser(page, 'player3');
	const asked = await answer(page, a);
	await page.goto('/admin');
	const note = page.locator('main > p[role=status]'), row = page.locator('[data-user="player2"]');
	const said = dialogs(page, false, true, true, false, true, true, false, true, true, false, 'too small', 'changed my mind', false, 'too bright', 'changed my mind');
	await row.getByRole('button', { name: 'Reset password' }).click();
	expect(asked.some((x) => x.path.endsWith('/reset'))).toBe(false);
	await row.getByRole('button', { name: 'Reset password' }).click();
	await expect(note).toContainText('New password for player2: new-one');
	a['/api/admin/users/player2/reset'] = { error: 'no such user' };
	await row.getByRole('button', { name: 'Reset password' }).click();
	await expect(note).toHaveText('no such user');

	const games = page.locator('[data-section="games"]');
	await expect(games).toContainText('9 (no limit)');
	await games.getByRole('button', { name: 'End now' }).first().click();
	await games.getByRole('button', { name: 'End now' }).first().click();
	await expect(note).toHaveText("Ended 'Long war'.");
	a['/api/admin/games/g1/end'] = { error: 'already over' };
	await games.getByRole('button', { name: 'End now' }).first().click();
	await expect(note).toHaveText('already over');

	const waiting = page.locator('[data-section="waiting"]');
	await expect(waiting.locator('tbody tr').first()).toContainText('Slow start (by invitation)');
	await expect(waiting.locator('tbody tr').first()).toContainText('Ann, 2 AIs');
	await expect(waiting.locator('tbody tr').last()).toContainText('nobody');
	await expect(waiting.getByRole('link', { name: 'Slow start' })).toHaveAttribute('href', /\/games\/aa$/);
	await waiting.getByRole('button', { name: 'Delete' }).first().click();               // cancelled
	expect(asked.some((x) => x.path.endsWith('/delete'))).toBe(false);
	await waiting.getByRole('button', { name: 'Delete' }).first().click();
	await expect(note).toHaveText("Deleted 'Slow start'.");
	await waiting.getByRole('button', { name: 'Delete' }).last().click();
	await expect(note).toHaveText('no such game');

	for (const kind of ['maps', 'themes']) {
		const sec = page.locator(`[data-section="${kind}"]`);
		await sec.getByRole('button', { name: 'Approve' }).first().click();
		await expect(note).toHaveText("'Map a' is public.");
		await sec.getByRole('button', { name: 'Not approved' }).last().click();         // cancelled
		await sec.getByRole('button', { name: 'Not approved' }).last().click();
		await expect(note).toHaveText("'Map b' is not approved.");
		await sec.locator('details > summary').click();
		await sec.getByRole('button', { name: 'Take back' }).first().click();
		await expect(note).toHaveText('gone');
	}
	expect(said.some((t) => t.includes('sent to Ann'))).toBe(true);
	expect(said.some((t) => t.includes('sent to player1'))).toBe(true);
	expect(asked.find((x) => x.path === '/api/admin/maps/b/review')!.body).toEqual({ approve: false, note: 'too small' });
});

test('admin: users, quick games, announcements and feedback, refused or empty', async ({ page }) => {
	const a: Record<string, object | null> = {
		'/api/admin/users/player2': { error: 'the last admin' },
		'/api/admin/quick': { ok: true, made: ['q1'], at: [0] },
		'/api/admin/quick_settings': { ok: true, keep: [{ players: 2, time_limit: 'd3', games: 3 }, { players: 4, time_limit: 'm5', games: 1 }] },
		'/api/admin/announcements': { announcements: [{ id: 1, text: 'Old', active: false, start: null, end: now - 99, by: 'x' }, { id: 2, text: 'Soon', active: false, start: now + 9999, end: null, by: 'x' }, { id: 3, text: 'Now', active: true, start: null, end: now + 999, by: 'x' }] },
		'/api/admin/feedback': { feedback: [{ id: 1, kind: 'bug', user: 'player2', time: now, text: 'It broke', game: 'g', turn: 4, context: 'star Vega', done: false, replied: null }, { id: 2, kind: 'idea', user: 'gone', time: null, text: 'Hm', game: 'g', turn: null, context: '', done: true, replied: now }] },
		'/api/admin/messages': { messages: [{ id: 1, kind: 'reply', to: 'player2', time: now, by: 'x', read: now, about: 'It broke', text: 'Fixed' }, { id: 2, kind: 'warning', to: 'player2', time: now, by: 'x', read: null, about: null, text: 'Be nice' }] }
	};
	await asDevUser(page, 'player3');
	await answer(page, a);
	await page.goto('/admin');
	const note = page.locator('main > p[role=status]');
	await page.getByLabel('player2: system password').click();
	await expect(note).toHaveText('the last admin');
	await page.getByLabel('player2: disabled').click();

	await page.getByLabel('quick game kind').selectOption('solo');
	await page.getByLabel('AIs in each solo game').selectOption('1');
	await page.getByLabel('AI level in solo games').selectOption('random');
	await page.getByLabel('how many quick games').selectOption('1');
	await page.getByLabel('quick game time limit').selectOption('m5');
	const quick = page.getByRole('button', { name: 'Make quick games' }), quickMsg = page.getByTestId('quick-msg');
	await quick.click();
	await expect(quickMsg).toHaveText('Made 1 quick game.');
	await expect(page.locator('[data-section="quick"]')).toContainText('solo against 1 AI (random)');
	a['/api/admin/quick'] = { errors: ['too many'] };
	await quick.click();
	await expect(quickMsg).toHaveText('too many');
	a['/api/admin/quick'] = null;
	await quick.click();
	await expect(quickMsg).toContainText('cannot be reached');
	const kept = page.getByTestId('keep').locator('tbody tr'), keepMsg = page.getByTestId('keep-msg');
	await expect(kept).toHaveCount(2);
	await expect(page.getByLabel('turn time, row 2')).toHaveValue('m5');
	await page.getByLabel('players, row 2').selectOption('6');                                // change one, add one, delete one
	await page.getByLabel('games to keep open, row 2').fill('4');
	await expect(keepMsg).toHaveText('Not saved yet.');
	await page.getByRole('button', { name: 'Add a row' }).click();
	await page.getByLabel('turn time, row 3').selectOption('d7');
	await page.getByRole('button', { name: 'Delete row 1' }).click();
	await expect(kept).toHaveCount(2);
	const sentKeep = page.waitForRequest((r) => r.url().endsWith('/quick_settings') && r.method() === 'POST');
	a['/api/admin/quick_settings'] = { ok: true, made: 7, keep: [] };
	const save = page.locator('[data-section="quick"]').getByRole('button', { name: 'Save' });
	await save.click();
	expect((await sentKeep).postDataJSON()).toEqual({ keep: [{ players: 6, time_limit: 'm5', games: 4 }, { players: 2, time_limit: 'd7', games: 3 }] });
	await expect(keepMsg).toHaveText('Saved. Made 7 games.');
	await expect(page.getByText('no games are made by themselves')).toBeVisible();
	a['/api/admin/quick_settings'] = { error: 'too many' };
	await save.click();
	await expect(keepMsg).toHaveText('too many');

	const ann = page.locator('[data-section="announcements"]');
	for (const t of ['ended', 'waiting', 'showing', 'until deleted', 'from the start']) await expect(ann).toContainText(t);
	a['/api/admin/announcements'] = { error: 'write something' };
	await ann.getByRole('button', { name: 'Add announcement' }).click();
	await expect(ann).toContainText('write something');

	const fb = page.locator('[data-section="feedback"]');
	await expect(fb).toContainText('game g turn 4 · star Vega');
	await fb.getByLabel('feedback done or not').selectOption('all');
	await expect(fb).toContainText('2 of 2');
	await fb.getByLabel('feedback replied or not').selectOption('yes');
	await expect(fb).toContainText('1 of 2');
	await fb.getByLabel('From date', { exact: true }).fill('2100-01-01');
	await expect(fb).toContainText('None match.');
	await fb.getByLabel('To date', { exact: true }).fill('2100-01-02');
	await fb.getByRole('button', { name: 'Clear filters' }).click();
	const sent = page.locator('[data-section="messages"]');
	await expect(sent).toContainText('About: “It broke”');
	await sent.getByLabel('type of message').selectOption('warning');
	await sent.getByLabel('messages to show').selectOption('read');
	await expect(sent).toContainText('None match.');
	await sent.getByRole('button', { name: 'Clear filters' }).click();

	await page.getByRole('button', { name: 'Message player2' }).click();
	const dlg = page.getByRole('dialog');
	a['/api/admin/messages'] = { error: 'write something' };
	await dlg.getByRole('button', { name: 'Send' }).click();
	await expect(dlg.getByRole('alert')).toHaveText('write something');
	a['/api/admin/messages'] = null;
	await dlg.getByRole('button', { name: 'Send' }).click();
	await expect(dlg.getByRole('alert')).toContainText('cannot be reached');
	await dlg.getByRole('button', { name: 'Cancel' }).click();
	for (const p of ['games', 'announcements', 'feedback', 'messages']) a[`/api/admin/${p}`] = {};
	a['/api/admin/maps'] = a['/api/admin/themes'] = {};
	a['/api/admin/users'] = { error: 'admins only' };
	await page.reload();
	await expect(page.getByText('admins only')).toBeVisible();
	await expect(page.getByText('Nothing to do.')).toBeVisible();
	await expect(page.getByText('No maps waiting.')).toBeVisible();
});

test('admin on AWS: subscriptions, agreed terms and people from Google', async ({ page }) => {
	const w = await onAws(page, { name: 'ann', roles: ['join', 'admin'] });
	const u = (name: string, more = {}) => ({ name, display: name, email: 'x@example.invalid', roles: ['join'], disabled: false, system_auth: false, created: now, last_seen: null, subscribed_until: null, terms: null, via: 'cognito', ...more });
	Object.assign(w.answers, {
		'/api/admin/users': { users: [u('ann', { display: 'Ann', terms: { at: now, ip: null, version: '1' } }), u('gus', { via: 'google', terms: { at: now, ip: '192.0.2.1', version: '1' }, subscribed_until: now + 9e6, bought_until: now + 8e6 }), u('off', { disabled: true })] },
		'/api/admin/users/gus': { ok: true }, '/api/admin/users/ann/reset': { ok: true, emailed: true },
		'/api/admin/quick_settings': { error: 'no' }
	});
	for (const p of ['games', 'announcements', 'feedback', 'messages', 'maps', 'themes']) w.answers[`/api/admin/${p}`] = {};
	const said = dialogs(page);
	await page.goto('/admin');
	await expect(page.locator('[data-user="ann"]')).toContainText('address not recorded');
	await expect(page.locator('[data-user="gus"]')).toContainText('signs in with google');
	await page.locator('[data-user="ann"]').getByRole('button', { name: 'Reset password' }).click();
	await expect(page.getByText('Cognito has emailed ann a code')).toBeVisible();
	expect(said[0]).toContain('Cognito emails them a code');
	await expect(page.locator('[data-user="gus"]')).toContainText('paid until');
	const field = page.getByLabel('gus: subscribed until', { exact: true });
	await field.fill('2027-05-01');
	await field.blur();
	await expect.poll(() => w.asked.find((x) => x.path === '/api/admin/users/gus')?.body).toEqual({ subscribed_until: Date.parse('2027-05-01T23:59:59Z') / 1000 });
	await page.getByRole('button', { name: 'gus: subscribed until: calendar' }).click();
	const cal = page.getByRole('dialog');
	await cal.getByRole('button', { name: 'Today' }).click();
	await page.getByRole('button', { name: 'gus: subscribed until: calendar' }).click();
	await page.mouse.click(3, 3);
	await expect(cal).toHaveCount(0);
	await page.getByRole('button', { name: 'gus: subscribed until: calendar' }).click();
	await page.setViewportSize({ width: 900, height: 420 });
	await expect(cal).toHaveCount(0);
	await field.scrollIntoViewIfNeeded();
	await page.getByRole('button', { name: 'gus: subscribed until: calendar' }).click();
	await cal.getByRole('button', { name: 'Clear' }).click();
	await expect.poll(() => w.asked.filter((x) => x.path === '/api/admin/users/gus').at(-1)?.body).toEqual({ subscribed_until: 0 });
});

test('creating a game with every choice', async ({ page }) => {
	await asDevUser(page, 'player1');
	const a: Record<string, object | ((b: object, real: () => Promise<Record<string, unknown[]>>) => Promise<object>)> = {
		'/api/games': { error: 'the name is taken' },
		'/api/options': async (_b, real) => { const o = await real(); return { ...o, maps: [...o.maps, { id: 'mine1', name: 'My map', stars: 20, max_players: 3, private: true }],
			themes: [{ id: 'theme:1', name: 'Mine', private: true }, { id: 'theme:2', name: 'Theirs', author: 'Ann', private: false }] }; }
	};
	const asked = await answer(page, a as never);
	await page.goto('/create');
	await page.getByLabel('Map', { exact: true }).selectOption('__random');
	await page.getByLabel('number of stars').fill('40');
	await page.getByLabel('Players', { exact: true }).selectOption('6');
	await page.getByLabel('Seat 2 kind').selectOption('invite');
	await page.getByLabel('Seat 2 user name').fill('player2');
	await page.getByLabel('Seat 3 AI level').selectOption('aggressive');
	await page.getByLabel('Seat 3 AI race').selectOption('alp');
	await page.getByLabel('Seat 1 entry point').selectOption('2');
	await page.getByLabel('race', { exact: true }).selectOption('human');
	await page.getByLabel("your people's name").fill('Terrans');
	await page.getByLabel('your color (not').fill('#123456');
	await page.getByLabel('Entry points').selectOption('random');
	await page.getByLabel('Start the game').selectOption({ label: 'by itself when every seat is taken' });
	await page.getByLabel('Turn time limit').selectOption('m5');
	await page.getByLabel('A player who misses the time limit').selectOption('skip');
	for (const l of [/players may share a race/, /no turn limit/, /opening purchase/, /expanded technology/, /each player gets a capital/, /plagues against one species/]) await page.getByLabel(l).click();
	const last = page.getByLabel(/Last human standing/);                            // always on with two or more people, never in a solo game
	await expect(last).toBeChecked();
	await expect(last).toBeDisabled();
	await page.getByLabel('Seat 2 kind').selectOption('ai');
	await expect(last).not.toBeChecked();
	await page.getByLabel('Seat 2 kind').selectOption('invite');
	await page.getByLabel('Seat 2 user name').fill('player2');
	await last.scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('ways.png') });
	const wins = page.getByLabel(/first to reach it wins/);
	const endless = page.getByTestId('endless'), ruleD = page.locator('label.blk', { hasText: 'D. Weaker planet shields' }).locator('input');        // no turn limit: shields must not make it endless
	await expect(endless).toContainText('Capture the Flag and last human standing cannot decide the game alone');
	await expect(endless).toHaveCSS('color', 'rgb(248, 81, 73)');
	await endless.scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('endless.png') });
	await ruleD.check();
	await expect(endless).toHaveCount(0);
	await ruleD.uncheck();
	await expect(endless).toBeVisible();
	await wins.first().check();
	await expect(endless).toHaveCount(0);
	await wins.last().check();
	await wins.last().uncheck();
	await page.getByLabel('Random disasters').selectOption({ index: 1 });
	await page.getByLabel('AI level that takes over').selectOption('cautious');
	await page.getByLabel('A player who leaves', { exact: true }).selectOption('freeze');
	await page.getByLabel('Times a player may be let back in').selectOption('2');
	await expect(page.getByRole('link', { name: 'Which rules suit a long game?' })).toHaveAttribute('href', /help#help-length$/);
	const rules = page.locator('fieldset.group'), share = rules.getByLabel('Colonies share research');
	await expect(share).toBeChecked();                                             // on unless switched off
	await share.uncheck();
	const parent = rules.locator('label.blk:has(+ label.sub) input').first(), sub = rules.locator('label.sub input').first();
	await parent.check();
	await sub.check();
	await parent.uncheck();
	await expect(sub).not.toBeChecked();
	await parent.check();
	await page.getByLabel('Look (art set)').selectOption('retro');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('alert')).toHaveText('the name is taken');
	const b = asked.find((x) => x.path === '/api/games')!.body;
	expect(b.settings.random_map.stars.length).toBe(40);
	expect(b.settings).toMatchObject({ deadline_minutes: 5, deadline_days: null, turns: null, missed_turn: 'skip', kicked_policy: 'freeze', rejoin_limit: 2, expanded_tech: true, shared_research: false, capture_the_flag: true, bioweapons: true, opening_purchase: false });
	expect(b.seats[1]).toMatchObject({ kind: 'invite', invite: 'player2' });
	expect(b.seats[0].entry).toBe(2);
	expect(b.me).toMatchObject({ race: 'human', name: 'Terrans', color: '#123456' });

	await page.getByLabel('number of stars').fill('1');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('alert')).toContainText('random map:');
	await page.getByLabel('Map', { exact: true }).selectOption('mine1');
	await expect(page.getByText('a private map: only for a game by invitation')).toBeVisible();
	await expect(page.getByLabel('Who can join')).toHaveValue('invite');
	await expect(page.getByLabel('Players', { exact: true })).toHaveValue('3');
	await page.getByLabel('Look (art set)').selectOption('theme:1');
	await expect(page.getByText('a private theme: only for a game by invitation')).toBeVisible();
	await page.getByLabel('I play in this game').uncheck();
	await page.getByLabel('Races', { exact: true }).selectOption('random');
	await page.getByLabel('Turn time limit').selectOption('');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect.poll(() => asked.filter((x) => x.path === '/api/games').at(-1)!.body.me).toBeNull();
	await asDevUser(page, 'player2');
	await answer(page, { '/api/me': async (_b: object, real: () => Promise<Record<string, { roles: string[] }>>) => { const r = await real(); r.user.roles = ['join']; return r; } } as never);
	await page.goto('/create');
	await expect(page.getByText('Ask an admin for the creator role to create games.')).toBeVisible();
});

const SALE = { url: 'https://billing.example/?claim=1', store: 'shop.example/popup-x', product: 'year', price: 'US$12 a year', player: 'sub-ann' };
/** A stand-in for FastSpring's script: its checkout closes at once with this order (null: closed without buying). */
async function pretendShop(page: Page, order: string | null, claims: number[]) {
	const asked: string[] = [];
	await page.route('https://sbl.onfastspring.com/**', (r) => r.fulfill({ contentType: 'text/javascript',
		body: `window.fastspring = { builder: { push: (x) => { window.pushed = x; setTimeout(() => window[document.getElementById('fsc-api').getAttribute('data-popup-closed')](${order ? JSON.stringify({ id: order }) : null})); } } };` }));
	await page.route('https://billing.example/**', (r) => {
		if (r.request().method() === 'POST') asked.push(r.request().postData()!);
		return r.fulfill({ status: r.request().method() === 'POST' ? claims.shift() ?? 500 : 200, json: {}, headers: { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization, content-type' } });
	});
	return asked;
}

test('buying a subscription: the checkout, the claim, and the account page', async ({ page }) => {
	const w = await onAws(page, { roles: ['join', 'admin'] });
	w.me.plan.billing = SALE;
	Object.assign(w.answers, { '/api/me/passkeys': {} });
	const claims = await pretendShop(page, 'order_1', [409, 200]);
	await page.goto('/subscribe');
	await expect(page.getByTestId('sale')).toContainText('only admins see this');
	await expect(page.getByTestId('sale')).toContainText('US$12 a year');
	await expect(page.getByTestId('sale')).toContainText('FastSpring reminds you by email, and we remind you in Sun Barons');
	w.me.plan = { ...w.me.plan, subscribed: true, subscribed_until: now + 9e6, bought: 'active', renews: true };
	await page.getByRole('button', { name: 'Subscribe', exact: true }).click();
	await expect(page.getByTestId('buy-msg')).toHaveText('Thank you! Your subscription is on.');
	expect(claims).toEqual(['{"order":"order_1"}', '{"order":"order_1"}']);
	expect(await page.evaluate(() => (window as never as { pushed: object }).pushed)).toMatchObject({ products: [{ path: 'year', quantity: 1 }], tags: { starfall_user: 'sub-ann' }, checkout: true });
	await expect(page.getByRole('link', { name: 'Manage your subscription' })).toHaveAttribute('href', 'https://shop.example/account');
	await expect(page.getByRole('button', { name: 'Subscribe', exact: true })).toHaveCount(0);
	await expect(page.getByTestId('renews')).toContainText('a reminder by email from FastSpring, and a message in Sun Barons');
	await page.goto('/account');
	await expect(page.getByRole('link', { name: 'Manage your subscription' })).toBeVisible();
	await expect(page.getByTestId('still-paying')).toBeVisible();
	w.me.plan.renews = false;
	await page.goto('/account');
	await expect(page.getByText('It does not renew by itself.')).toBeVisible();
	await expect(page.getByTestId('still-paying')).toHaveCount(0);
	await page.goto('/subscribe');
	await expect(page.getByTestId('renews')).toContainText('does not renew');
	w.me.plan.bought = 'canceled';                                                // cancelled: kept to the end, no reminders promised
	await page.goto('/subscribe');
	await expect(page.getByTestId('renews')).toContainText("won't be charged again");
	await expect(page.getByTestId('renews')).not.toContainText('30, 15 and 7');
	await page.goto('/account');
	await expect(page.getByTestId('renews')).toContainText('You cancelled it. You keep your subscription until');
	await expect(page.getByText('It does not renew by itself.')).toHaveCount(0);
	await page.goto('/privacy');
	await expect(page.getByText('Payments:')).toBeVisible();
	await expect(page.locator('main')).toContainText('Sun Barons sends no email (Cognito sends the codes to check your address or reset your password, and FastSpring sends receipts');
	await expect(page.locator('main')).toContainText('except what FastSpring needs for a purchase (see Payments). There are no ads');
	await expect(page.locator('.links')).toHaveText('← Help · License · Terms of service');
});

test('buying a subscription early, with a gift from the admins still running', async ({ page }) => {
	const w = await onAws(page, { roles: ['join'] });
	w.me.cloud.subscriptions = 'live';
	w.me.plan = { ...w.me.plan, subscribed: true, subscribed_until: now + 9e6, bought: null, renews: false, billing: SALE };
	Object.assign(w.answers, { '/api/me/passkeys': {} });
	await pretendShop(page, 'order_1', [200]);
	await page.goto('/account');
	await expect(page.getByTestId('gift')).toContainText('A gift from the admins');
	await expect(page.getByTestId('renews')).toHaveCount(0);
	await page.getByTestId('gift').getByRole('link', { name: 'buy a subscription' }).click();
	await expect(page.getByTestId('gift')).toContainText('its year starts on the day you pay');
	w.me.plan = { ...w.me.plan, bought: 'active', renews: true };
	await page.getByRole('button', { name: 'Subscribe', exact: true }).click();
	await expect(page.getByTestId('buy-msg')).toHaveText('Thank you! Your subscription is on.');
	await expect(page.getByTestId('gift')).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Subscribe', exact: true })).toHaveCount(0);
	w.me.plan = { ...w.me.plan, bought: 'deactivated', renews: false };                // the bought one ended, the gift goes on
	await page.goto('/subscribe');
	await expect(page.getByRole('button', { name: 'Subscribe', exact: true })).toBeVisible();
	await expect(page.getByTestId('renews')).toHaveCount(0);
});

test('buying a subscription: closed, blocked, and not confirmed yet', async ({ page }) => {
	const w = await onAws(page, {});
	w.me.cloud.subscriptions = 'live';
	w.me.plan.billing = SALE;
	await page.route('https://sbl.onfastspring.com/**', (r) => r.abort());
	await page.goto('/subscribe');
	const buy = page.getByRole('button', { name: 'Subscribe', exact: true }), msg = page.getByTestId('buy-msg');
	await expect(page.getByTestId('sale')).not.toContainText('only admins');
	await buy.click();
	await expect(msg).toContainText('could not be loaded');
	await page.unroute('https://sbl.onfastspring.com/**');
	await page.route('https://sbl.onfastspring.com/**', (r) => r.fulfill({ contentType: 'text/javascript', body: '' }));
	await buy.click();
	await expect(msg).toContainText('could not be loaded');
	await page.unroute('https://sbl.onfastspring.com/**');
	await pretendShop(page, null, []);
	await buy.click();
	await expect(msg).toHaveCount(0);
	await expect(buy).toBeEnabled();
	await page.reload();
	await pretendShop(page, 'order_2', []);
	await buy.click();
	await expect(msg).toContainText('order number: order_2', { timeout: 12_000 });
	const out = await onAws(page, null);
	out.me.cloud.subscriptions = 'live';
	await page.goto('/subscribe');
	await expect(page.getByRole('link', { name: 'Sign in' })).toBeVisible();
	await expect(buy).toHaveCount(0);
});

test('AWS: the free account sees its limits', async ({ page }) => {
	const w = await onAws(page, {}, {});
	w.me.plan.next_free_game = now + 86400;
	const options = await (await page.request.get('/api/options', { headers: { 'X-Dev-User': 'player1' } })).json();
	Object.assign(w.answers, { '/api/games': { mine: [], open: [], others: [] }, '/api/tutorials': {}, '/api/me/passkeys': {}, '/api/options': options, '/api/maps': { mine: [], public: [] }, '/api/themes': { mine: [], public: [] } });
	await page.goto('/');
	await expect(page.getByTestId('next-free')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Create a game' })).toBeDisabled();
	await page.goto('/account');
	await expect(page.getByTestId('plan')).toContainText('your next free game');
	for (const p of ['/create', '/maps', '/themes']) {
		await page.goto(p);
		await expect(page.getByTestId('free-limits')).toBeVisible();
	}
	w.me.plan = { subscribed: true, subscribed_until: now + 9e6 };
	await page.goto('/account');
	await expect(page.getByTestId('plan')).toContainText('Subscribed until');
	await page.goto('/subscribe');
	await expect(page.getByTestId('subscribed')).toBeVisible();
	await page.goto('/help');
	await expect(page.getByTestId('help-subscribe')).toBeVisible();
	await page.getByRole('button', { name: 'Sign out' }).click();
	await expect.poll(() => w.went.at(-1)).toMatch(/login\.example\/logout/);
});

test('AWS: the account page changes the password and passkeys at Cognito', async ({ page }) => {
	const w = await onAws(page, {}, {}, { ListWebAuthnCredentials: { Credentials: [{ CredentialId: 'c1', FriendlyCredentialName: 'phone', CreatedAt: now }, { CredentialId: 'c2', CreatedAt: now }] },
		StartWebAuthnRegistration: { CredentialCreationOptions: { challenge: 'AAEC', user: { id: 'AwQ', name: 'ann', displayName: 'Ann' }, rp: { name: 'x' }, pubKeyCredParams: [{ type: 'public-key', alg: -7 }] } } });
	const said = dialogs(page, false, true, true, false, true);
	await page.addInitScript(() => {
		const bin = new Uint8Array([1, 2]).buffer;
		let n = 0;
		navigator.credentials.create = async () => { if (n++) throw new DOMException('no', 'NotAllowedError'); return { id: 'k', rawId: bin, type: 'public-key', response: { clientDataJSON: bin, attestationObject: bin } } as never; };
	});
	await page.goto('/account');
	const msg = page.getByTestId('passkey-msg');
	await expect(page.locator('[data-passkey="phone"]')).toBeVisible();
	await page.getByRole('button', { name: 'Add a passkey' }).click();
	await expect(msg).toContainText('Passkey added.');
	expect(w.actions).toContain('CompleteWebAuthnRegistration');
	await page.getByRole('button', { name: 'Add a passkey' }).click();
	await expect(msg).toContainText('cancelled');
	const remove = page.locator('[data-passkey="phone"]').getByRole('button', { name: 'Remove' });
	await remove.click();
	expect(w.actions).not.toContain('DeleteWebAuthnCredential');
	await remove.click();
	await expect.poll(() => w.actions).toContain('DeleteWebAuthnCredential');
	w.idp.DeleteWebAuthnCredential = { __type: 'LimitExceededException' };
	await remove.click();
	await expect(msg).toContainText('too many tries');

	await page.getByLabel('current password', { exact: true }).fill('old');
	await page.getByLabel('new password', { exact: true }).fill('new');
	const change = page.getByRole('button', { name: 'Change', exact: true });
	await change.click();
	await expect(page.getByText('Password changed.')).toBeVisible();
	w.idp.ChangePassword = { __type: 'NotAuthorizedException' };
	await change.click();
	await expect(page.getByText('the current password is wrong')).toBeVisible();

	const del = page.getByRole('button', { name: 'Delete my account' });
	await del.click();
	w.answers['/api/me/delete'] = { error: 'sign in again first', reauth: true };
	await del.click();
	await expect(page.getByRole('alert')).toHaveText('sign in again first');
	expect(said.at(-1)).toContain('Delete your account for good?');
	await page.getByRole('button', { name: 'Sign in again' }).click();
	await expect.poll(() => w.went.at(-1)).toMatch(/login\.example\/oauth2\/authorize.*prompt=login/);
	w.idp.ListWebAuthnCredentials = { __type: 'X', message: 'Cognito is away' };
	await page.goto('/account');
	await expect(msg).toHaveText('Cognito is away');
	w.answers['/api/me/delete'] = { ok: true };
	await del.click();
	await expect.poll(() => w.went.at(-1)).toMatch(/login\.example\/logout/);
});

test('AWS: people from Google and Facebook have no password here', async ({ page }) => {
	const w = await onAws(page, { via: 'google', email: null, roles: [] });
	await page.goto('/account');
	await expect(page.getByText('You sign in with your Google account')).toBeVisible();
	await expect(page.getByText('no email · roles: none')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Passkeys' })).toHaveCount(0);
	w.me.user.via = 'facebook';
	await page.reload();
	await expect(page.getByText('You sign in with your Facebook account')).toBeVisible();
});

test('AWS: signing in through Cognito and coming back', async ({ page }) => {
	const w = await onAws(page, null, {}, {});
	Object.assign(w.answers, { '/api/me/claim_guest': { ok: true }, '/api/games': { mine: [], open: [], others: [] }, '/api/notices': {}, '/api/tutorials': {} });
	await page.goto('/');
	await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible();      // (now it knows nobody is signed in)
	await page.evaluate(() => localStorage.setItem('sfToken', 'guest-token'));
	w.me.user = { name: 'guest1', roles: ['join'], guest: true };
	await page.goto('/help');                                                    // from another page: '/#expired' is then a full load
	await page.goto('/#expired');
	await expect(page.getByText('You were signed out.')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Keep your lessons', exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Create an account' }).click();
	await expect.poll(() => w.went.at(-1)).toMatch(/login\.example\/signup/);
	await page.goto('/auth/callback?error=access_denied');
	await expect(page.getByRole('alert')).toHaveText('access_denied');
	const state = await page.evaluate(() => localStorage.getItem('sfState'));
	const exp = btoa(JSON.stringify({ exp: now + 3600 }));
	w.idp.token = { id_token: `h.${exp}.s`, access_token: 'a', refresh_token: 'r' };
	w.me.user = { name: 'ann', display: 'Ann', roles: ['join'], via: 'cognito', guest: false };
	await page.goto(`/auth/callback?code=c&state=${state}`);
	await expect(page.locator('header')).toContainText('Ann');
	await expect.poll(() => w.asked.find((x) => x.path === '/api/me/claim_guest')?.body).toEqual({ token: 'guest-token' });
	await page.goto('/auth/callback?code=c&state=forged');
	await page.getByRole('button', { name: 'Try again' }).click();
	await expect.poll(() => w.went.at(-1)).toMatch(/login\.example\/oauth2\/authorize/);
});

test('AWS: agreeing to the terms can fail', async ({ page }) => {
	const w = await onAws(page, {}, { terms_needed: '1' });
	w.answers['/api/me/terms'] = { error: 'the terms changed' };
	await page.goto('/');
	await page.getByRole('checkbox').check();
	await page.getByRole('button', { name: 'Continue' }).click();
	await expect(page.getByRole('alert')).toHaveText('the terms changed');
	w.answers['/api/me/terms'] = null;
	await page.getByRole('button', { name: 'Continue' }).click();
	await expect(page.getByRole('alert')).toContainText('cannot be reached');
});

test('a local account: refusals on the account page', async ({ page }) => {
	await asDevUser(page, 'player2');
	const a: Record<string, object> = { '/api/me/passkeys': { passkeys: [{ id: 'k', name: 'phone', created: now, last_used: now }] }, '/api/me/display': { error: 'too long' }, '/api/me/password': { error: 'wrong' },
		'/api/me/passkeys/begin': { error: 'not now' }, '/api/me/passkeys/delete': { ok: true, passkeys: [] }, '/api/me/delete': { error: 'wrong password' } };
	await answer(page, a);
	dialogs(page, false, true, false, true);
	await page.goto('/account');
	await expect(page.locator('[data-passkey="phone"]')).toContainText('last used');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByText('too long')).toBeVisible();
	await page.getByLabel('current password', { exact: true }).fill('a');
	await page.getByRole('button', { name: 'Change', exact: true }).click();
	await expect(page.getByText('wrong', { exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Add a passkey' }).click();
	await expect(page.getByTestId('passkey-msg')).toHaveText('not now');
	a['/api/me/passkeys/begin'] = { ok: true, id: 'x', options: {} };
	await page.getByRole('button', { name: 'Add a passkey' }).click();
	await expect(page.getByTestId('passkey-msg')).not.toHaveText('not now');
	const remove = page.locator('[data-passkey="phone"]').getByRole('button', { name: 'Remove' });
	await remove.click();
	await remove.click();
	await expect(page.getByText('None yet.')).toBeVisible();
	const del = page.getByRole('button', { name: 'Delete my account' });
	await del.click();
	await del.click();
	await expect(page.getByRole('alert')).toHaveText('wrong password');
	a['/api/me/passkeys'] = { passkeys: [], available: false };
	await answer(page, { '/api/me': async (_b: object, real: () => Promise<Record<string, object>>) => { const r = await real(); Object.assign(r.user, { system_auth: true, display: null }); return r; } } as never);
	await page.reload();
	await expect(page.getByText('Passkeys are not installed on this server.')).toBeVisible();
	await expect(page.getByText("You sign in with this computer's account password (PAM).")).toBeVisible();
	await page.addInitScript(() => Object.defineProperty(window, 'isSecureContext', { value: false }));
	a['/api/me/passkeys'] = { passkeys: [] };
	await page.reload();
	await expect(page.getByText('Passkeys need a secure address')).toBeVisible();
});

test('one game: errors, rare states, invitations and players who left', async ({ page }) => {
	await asDevUser(page, 'player1');
	const g: Record<string, unknown> = { id: 'g1', name: 'Rare', creator: 'player1', created: now, status: 'lobby', visibility: 'invite', race_choice: 'pick', side_choice: 'pick', auto_start: true, delete_at: now + 9e5,
		art_set: 'theme:9', art_name: 'Neon', map: { id: 'frontier', name: 'The Frontier', entries: 4 }, settings: { scenario: 'standard' }, taken: { races: ['alp'], entries: [2] }, shared_races: false, me: null, can_manage: true, invite_code: null, left: [],
		seats: [{ seat: 0, kind: 'open', user: null }, { seat: 1, kind: 'invite', user: null, invite: 'player2', invite_display: 'Bob' }, { seat: 2, kind: 'invite', user: null, invite: 'player1' }, { seat: 3, kind: 'open', user: 'player3', chosen: true }] };
	const a: Record<string, object> = { '/api/games/g1': g, '/api/games/g1/join': { errors: ['that race is taken'] }, '/api/games/g1/code': { ok: true }, '/api/games/g1/readmit': { ok: true }, '/api/games/g1/identity': { ok: true } };
	const asked = await answer(page, a);
	dialogs(page, false, true, true);
	await page.goto('/games/g1?code=abc');
	await expect(page.locator('main')).toContainText('starts by itself when every seat is taken');
	await expect(page.locator('main')).toContainText('waiting for Bob');
	await expect(page.locator('main')).toContainText('Look: Neon');
	await page.getByLabel('race', { exact: true }).first().selectOption('human');
	await page.getByLabel("your people's name").fill('Us');
	await page.getByLabel('entry point').first().selectOption('3');
	await page.getByRole('button', { name: 'Take this seat' }).first().click();
	await expect(page.getByRole('alert')).toHaveText('that race is taken');
	expect(asked.find((x) => x.path.endsWith('/join'))!.body).toMatchObject({ code: 'abc', seat: 0, entry: 3, identity: { race: 'human', name: 'Us' } });
	await page.getByRole('button', { name: 'Turn it on' }).click();
	Object.assign(g, { invite_code: 'zz', me: 'p1', art_set: 'retro', art_name: null, auto_start: false });
	g.seats = [{ seat: 0, kind: 'open', user: 'player1', race: 'human', human_name: 'Us', color: '#123456', side: 'Us', entry: 2 }, { seat: 1, kind: 'open', user: null }, { seat: 2, kind: 'ai', ai_level: 'balanced' }];
	await page.addInitScript(() => {
		Object.defineProperty(navigator, 'clipboard', { value: { writeText: () => Promise.reject(new Error('no')) } });
		Object.defineProperty(navigator, 'share', { value: () => Promise.reject(new Error('closed')) });
	});
	await page.reload();
	await page.getByRole('button', { name: 'Copy invitation link' }).click();
	await page.getByLabel('invitation link').focus();
	await page.getByRole('button', { name: 'Share…' }).click();
	await page.getByRole('button', { name: 'New link' }).click();
	await page.getByRole('button', { name: 'Turn the link off' }).click();
	await expect.poll(() => asked.filter((x) => x.path.endsWith('/code')).map((x) => x.body.action)).toEqual(['new', 'off']);
	await page.waitForLoadState('networkidle');
	await page.getByLabel('entry point').selectOption('');
	await page.getByRole('button', { name: 'Save my choice' }).click();
	await expect.poll(() => asked.find((x) => x.path.endsWith('/identity'))?.body).toMatchObject({ entry: null, identity: { race: 'human', name: 'Us' } });

	Object.assign(g, { status: 'running', visibility: 'public', race_choice: 'random', side_choice: 'random', art_set: 'odd', me: null, left: [{ player: 'p2', user: 'player2', how: 'resigned', turn: 3 }, { player: 'p3', display: 'Cat', how: 'kicked', turn: 4, rejoin: 'their empire is gone' }] });
	await page.reload();
	await expect(page.locator('main')).toContainText('player2 resigned on turn 3');
	await expect(page.locator('main')).toContainText('cannot come back: their empire is gone');
	await page.getByRole('button', { name: 'Let back in' }).click();
	await expect.poll(() => asked.find((x) => x.path.endsWith('/readmit'))?.body).toEqual({ player: 'p2' });
	Object.assign(g, { status: 'finished', art_set: null, map: null, left: null, seats: [{ seat: 0, kind: 'open', user: 'player1' }] });
	await page.reload();
	await expect(page.getByTestId('delete-at')).toContainText('Finished games are kept 90 days');
	Object.assign(g, { status: 'lobby', side_choice: 'pick' });
	await page.reload();
	await expect(page.locator('main')).toContainText('race given at the start');
	await page.getByRole('button', { name: 'Save my choice' }).click();
	a['/api/games/g1'] = { error: 'no such game' };
	await page.reload();
	await expect(page.getByText('no such game')).toBeVisible();
});

test('the games page without a server, and lessons that will not start', async ({ page }) => {
	await asDevUser(page, 'player1');
	const lessons = [{ id: 'l1', name: 'One', blurb: 'x', done: true, game: 'g' }, { id: 'l2', name: 'Two', blurb: 'x', done: false, game: 'h' }, { id: 'l3', name: 'Three', blurb: 'x', done: false }];
	const game = (id: string, more = {}) => ({ id, name: id, creator: 'x', status: 'running', visibility: 'public', created: now, turn: 1, seats: [{ kind: 'open', user: 'x', display: 'X', side: 'Alp', color: '#fff' }], settings: { scenario: 'standard' }, ...more });
	const a: Record<string, object | null> = { '/api/tutorials': { lessons }, '/api/tutorial': { error: 'try later' }, '/api/notices': { notices: [{ id: 1, kind: 'x', time: now, text: 'You won', game: 'g' }] },
		'/api/notices/dismiss': { ok: true }, '/api/games': (async () => null) as never };
	a['/api/games'] = { mine: [game('Late', { me: 'p1', deadline: now - 60, my_move: true, unread: 2 }), game('Real', { me: 'p1', deadline: now + 20, deadline_minutes: 5, visibility: 'invite' })], open: [], others: [game('Lesson', { tutorial: true, settings: null })] };
	await answer(page, a);
	dialogs(page, false, true);
	await page.goto('/');
	await expect(page.locator('[data-game="Late"]')).toContainText('your move');
	await expect(page.locator('[data-game="Real"]')).toContainText('waiting for others');
	await page.getByRole('button', { name: 'Dismiss' }).click();
	await expect(page.getByText('You won')).toHaveCount(0);
	await page.locator('details.learn > summary').click();
	const one = page.locator('[data-lesson="l1"]');
	await one.getByRole('button', { name: 'Start again' }).click();
	await one.getByRole('button', { name: 'Start again' }).click();
	await expect(page.getByText('try later')).toBeVisible();
	await page.getByLabel('AIs in a quick solo game').selectOption('1');
	a['/api/games'] = { error: 'too many games' };
	await page.getByRole('button', { name: 'Quick solo game' }).click();
	await expect(page.getByText('Quick solo game: too many games')).toBeVisible();
	a['/api/games'] = { ok: true, id: 'n1', mine: [], open: [] };
	a['/api/games/n1/start'] = { errors: ['no map'] };
	await page.getByRole('button', { name: 'Quick solo game' }).click();
	await expect(page.getByText('Quick solo game: no map')).toBeVisible();
	await page.evaluate(() => localStorage.setItem('starfall.lobby.open', '{bad'));
	a['/api/games'] = null;
	await page.reload();
	await expect(page.locator('main p.err')).toContainText('cannot be reached');
	a['/api/me'] = null;
	await page.reload();
	await expect(page.locator('main p.err')).toContainText('cannot be reached');
});

test('maps: refusals, uploads and the generator', async ({ page }) => {
	await page.setViewportSize({ width: 1200, height: 1500 });
	await asDevUser(page, 'player1');
	const map = { format: 2, name: 'Tiny', description: 'x', stars: [{ name: 'Sol', x: 0, y: 0, type: 'G' }, { name: 'Odd', x: 3, y: 3, type: 'Z' }, { name: 'Red', x: -3, y: 2, type: 'M' }], clouds: [{ x: 1, y: 1, r: 0.5 }], entries: [{ x: 5, y: 0 }, { x: -5, y: 0 }], home_stars: ['Sol'], guarded: 'Red', max_players: 2 };
	const m = (id: string, status: string, more = {}) => ({ id, name: id, status, stars: 3, max_players: 2, updated: now, note: null, author_display: null, ...more });
	const a: Record<string, object> = { '/api/maps': { mine: [m('one', 'private'), m('two', 'pending'), m('three', 'rejected', { note: 'too small' })], public: [m('pub', 'public')], can_make: true, star_odds: null },
		'/api/maps/one': { map, owner: 'player1', check: { ok: false, errors: ['too few stars'], warnings: ['odd star'] } }, '/api/maps/pub': { map, owner: 'x', check: null }, '/api/maps/two': { error: 'gone' }, '/api/maps/three': { error: 'gone' },
		'/api/maps/check': { ok: true, errors: [], warnings: [] }, '/api/maps/one/share': { ok: true }, '/api/maps/two/share': { ok: true }, '/api/maps/three/share': { error: 'not now' }, '/api/maps/one/delete': { ok: true }, '/api/maps/two/delete': { error: 'in use' } };
	const asked = await answer(page, a);
	dialogs(page, false, true, true);
	await page.goto('/maps?view=one');
	const note = page.locator('main > p[role=status]'), row = (id: string) => page.locator(`[data-map="${id}"]`), check = page.getByTestId('map-check');
	await expect(check).toContainText('✗ too few stars');
	await expect(check).toContainText('⚠ odd star');
	a['/api/maps'] = { ...a['/api/maps'], error: 'name it first' };
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(note).toHaveText('Not saved: fix the errors first.');
	a['/api/maps'] = { ...a['/api/maps'], error: undefined, ok: true, id: 'one', was_public: true, warnings: [] };
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(note).toContainText('private again');
	await page.getByRole('button', { name: 'Download' }).first().click();
	for (const b of ['home stars', 'guarded star', 'clouds']) await page.getByRole('button', { name: b, exact: true }).click();
	await expect(note).toBeVisible();
	await page.getByRole('button', { name: 'Check' }).click();

	const editor = page.getByTestId('map-editor'), box = (await editor.boundingBox())!;
	const pick = (l: string) => page.getByRole('radio', { name: l }).check(), clouds = () => page.getByText(/cloud discs/).innerText();
	const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
	await page.mouse.move(cx, cy);
	await page.mouse.wheel(0, 100);
	await page.mouse.wheel(0, -100);
	await page.mouse.down();
	await page.mouse.move(cx + 30, cy + 10);
	await page.mouse.up();
	await page.getByRole('button', { name: 'Zoom out' }).click();
	await page.getByRole('button', { name: 'Zoom in' }).click();
	await page.getByRole('button', { name: 'Fit' }).click();
	const at = async (sel: string) => { const b = (await editor.locator(sel).last().boundingBox())!; return [b.x + b.width / 2, b.y + b.height / 2] as const; };
	await pick('Paint cloud');
	await page.getByLabel('brush size').fill('0.5');
	const sol = await at('[data-star="Sol"] circle');
	await page.mouse.move(sol[0], sol[1]);
	await page.mouse.down();
	await page.mouse.move(sol[0] - 60, sol[1] + 180, { steps: 60 });
	await page.mouse.up();
	const painted = await clouds();
	await pick('Erase cloud');
	const from = await at('[data-star="Sol"] circle');
	await page.mouse.move(from[0] - 60, from[1] + 180);
	await page.mouse.down();
	await page.mouse.move(from[0], from[1], { steps: 60 });
	await page.mouse.up();
	expect(await clouds()).not.toBe(painted);
	await pick('Entry points');
	const e1 = await at('[data-entry="1"] rect');
	await page.mouse.click(...e1);
	await page.mouse.click(...e1);
	await expect(editor.locator('[data-entry]')).toHaveCount(2);
	await pick('Home stars');
	await page.getByLabel('entry for the home star').selectOption('1');
	await page.mouse.click(...(await at('[data-star="Odd"] circle')));
	await expect(editor.locator('[data-star="Odd"]')).toContainText('home 1');
	await page.mouse.click(...(await at('[data-star="Odd"] circle')));                       // the same star for the other entry: moved
	await expect(editor.locator('[data-star="Odd"]')).toContainText('home 2');
	const corner = async () => { const b = (await editor.boundingBox())!; await page.mouse.click(b.x + 6, b.y + 6); };
	await corner();
	await pick('Guarded star');
	await corner();
	const red = await at('[data-star="Red"] circle');
	await page.mouse.click(...red);
	await expect(editor.locator('[data-star="Red"]')).not.toContainText('guarded');
	await page.mouse.click(...(await at('[data-star="Red"] circle')));
	await expect(editor.locator('[data-star="Red"]')).toContainText('guarded');
	await page.getByRole('button', { name: 'Close' }).click();

	await row('two').getByRole('button', { name: 'Edit' }).click();
	await expect(note).toHaveText('gone');
	await row('two').getByRole('button', { name: 'Download' }).click();
	await row('one').getByRole('button', { name: 'Offer to everyone' }).click();
	await expect(note).toContainText('waits for an admin');
	await row('two').getByRole('button', { name: 'Make private' }).click();
	await expect(note).toContainText('is private again');
	await row('three').getByRole('button', { name: 'Offer to everyone' }).click();
	await expect(note).toHaveText('not now');
	await row('one').getByRole('button', { name: 'Edit' }).click();
	await row('one').getByRole('button', { name: 'Delete' }).click();
	expect(asked.some((x) => x.path.endsWith('/delete'))).toBe(false);
	await row('one').getByRole('button', { name: 'Delete' }).click();
	await expect(note).toHaveText('Deleted.');
	await expect(editor).toHaveCount(0);
	await row('two').getByRole('button', { name: 'Delete' }).click();
	await expect(note).toHaveText('in use');
	await row('pub').getByRole('button', { name: 'View' }).click();
	await page.getByRole('button', { name: 'Close' }).click();
	await row('pub').getByRole('button', { name: 'Copy to my maps' }).click();
	await expect(check).toContainText('All checks pass.');
	await page.getByLabel('Name', { exact: true }).last().fill('Big');
	await expect(page.getByLabel('Stars', { exact: true })).toHaveAttribute('max', '500');
	await page.getByLabel('Stars', { exact: true }).fill('3');
	await page.getByRole('button', { name: 'Generate' }).click();
	await expect(note).toHaveClass(/^err/);
	await page.getByLabel('Stars', { exact: true }).fill('30');
	await page.getByLabel(/let the generator pick entry/).uncheck();
	await page.getByRole('button', { name: 'Generate' }).click();
	await page.getByRole('button', { name: 'entry points, home stars and guarded star' }).click();
	const file = page.getByLabel('Or upload a map file (JSON)');
	await file.setInputFiles({ name: 'x.json', mimeType: 'application/json', buffer: Buffer.from('{no') });
	await expect(note).toHaveText('That file is not JSON.');
	await file.setInputFiles({ name: 'x.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify({ stars: [], name: '' })) });
	await page.getByRole('button', { name: 'home stars', exact: true }).click();
	await page.getByRole('button', { name: 'Download' }).first().click();
	a['/api/maps'] = { mine: [], public: [], can_make: false };
	await page.goto('/maps?view=two');
	await expect(page.getByText('Making maps needs the creator role.')).toBeVisible();
});

test('themes: every control, refusals and uploads', async ({ page }) => {
	await asDevUser(page, 'player1');
	const theme = { format: 1, name: 'Neon', description: 'bright', base: 'retro', font: null, ui: { accent: '#f0f', bg: '#11223344' } };
	const t = (id: string, status: string, more = {}) => ({ id, name: id, status, base: 'minimal', pictures: 1, note: null, author_display: 'Ann', ...more });
	const a: Record<string, object> = { '/api/themes': { mine: [t('one', 'private'), t('two', 'public'), t('three', 'rejected', { note: 'too bright' })], public: [t('pub', 'public')], can_make: true, fonts: ['mono', 'serif'], pictures: ['star', 'ship_scout', 'planet_sub_terran'] },
		'/api/themes/one': { theme, owner: 'player1' }, '/api/themes/pub': { theme, owner: 'x' }, '/api/themes/two': { error: 'gone' }, '/api/themes/check': { ok: true, errors: [], warnings: ['pale'], theme },
		'/api/themes/one/share': { ok: true }, '/api/themes/two/share': { ok: true }, '/api/themes/three/share': { error: 'not now' }, '/api/themes/one/delete': { ok: true }, '/api/themes/two/delete': { error: 'in use' } };
	const asked = await answer(page, a);
	dialogs(page, false, true, true);
	await page.goto('/themes?view=one');
	const note = page.locator('main > p[role=status]'), row = (id: string) => page.locator(`[data-theme="${id}"]`), ed = page.locator('#editor');
	await expect(page.getByTestId('theme-check')).toContainText('⚠ pale');
	await ed.getByLabel('Colors: background').fill('#101010');
	await ed.getByTitle("Back to the set's color").first().click();
	await ed.getByLabel('Players: Alp').fill('#00ff00');
	await ed.getByLabel('Cloud color').fill('#222222');
	await ed.getByLabel('see-through').fill('0.5');
	await ed.getByLabel('Route color').fill('#333333');
	await ed.getByLabel('Range color').fill('#444444');
	await ed.getByRole('button', { name: 'as the set' }).click();
	await ed.getByLabel('Font').selectOption('mono');
	await ed.getByLabel('Start from').selectOption('parchment');
	await ed.getByLabel(/light colors/).check();
	const pic = ed.locator('[data-pic="ship_scout"]');
	await pic.locator('input').setInputFiles({ name: 's.svg', mimeType: 'image/svg+xml', buffer: Buffer.from('<svg/>') });
	await pic.getByRole('button', { name: 'remove' }).click();
	await expect(pic).toContainText('from the set');
	const checks = () => asked.filter((x) => x.path.endsWith('/check'));
	await pic.locator('input').setInputFiles({ name: 's.svg', mimeType: 'image/svg+xml', buffer: Buffer.from('<svg/>') });
	await expect.poll(() => checks().at(-1)?.body.theme.pictures.ship_scout).toBe('<svg/>');          // the preview follows an upload
	await ed.getByRole('button', { name: 'Download' }).click();
	a['/api/themes'] = { ...a['/api/themes'], error: 'name it first' };
	await ed.getByRole('button', { name: 'Save' }).click();
	await expect(note).toHaveText('Not saved: fix the errors first.');
	a['/api/themes'] = { ...a['/api/themes'], error: undefined, ok: true, id: 'one', was_public: true };
	await ed.getByRole('button', { name: 'Save' }).click();
	await expect(note).toContainText('private again');
	await row('two').getByRole('button', { name: 'Edit' }).click();
	await expect(note).toHaveText('gone');
	await row('one').getByRole('button', { name: 'Offer to everyone' }).click();
	await expect(note).toContainText('waits for an admin');
	await row('two').getByRole('button', { name: 'Make private' }).click();
	await expect(note).toContainText('is private again');
	await row('three').getByRole('button', { name: 'Offer to everyone' }).click();
	await expect(note).toHaveText('not now');
	await row('one').getByRole('button', { name: 'Delete' }).click();
	expect(asked.some((x) => x.path.endsWith('/delete'))).toBe(false);
	await row('one').getByRole('button', { name: 'Delete' }).click();
	await expect(note).toHaveText('Deleted.');
	await expect(ed).toHaveCount(0);
	await row('two').getByRole('button', { name: 'Delete' }).click();
	await expect(note).toHaveText('in use');
	await row('pub').getByRole('button', { name: 'View' }).click();
	await expect(ed).toContainText('bright');
	await ed.getByRole('button', { name: 'Close' }).click();
	await row('pub').getByRole('button', { name: 'Copy to my themes' }).click();
	await expect(ed.getByLabel('Name')).toHaveValue('Neon (copy)');
	const file = page.getByLabel('or upload a theme file');
	await file.setInputFiles({ name: 'x.json', mimeType: 'application/json', buffer: Buffer.from('{no') });
	await expect(note).toHaveText('That file is not JSON.');
	await file.setInputFiles({ name: 'x.json', mimeType: 'application/json', buffer: Buffer.from('{"base":"odd"}') });
	a['/api/themes/check'] = { ok: true, errors: [], warnings: [] };
	await ed.getByLabel('Name').fill('');
	await expect(page.getByTestId('theme-check')).toContainText('passes the checks');
	await ed.getByRole('button', { name: 'Download' }).click();
	a['/api/themes'] = { mine: [], public: [], can_make: false, fonts: [], pictures: [] };
	await page.goto('/themes');
	await expect(page.getByText('Ask an admin for the creator role to make themes.')).toBeVisible();
	await page.goto('/art?set=theme:one');
	await expect(page.locator('.samples svg').first()).toBeVisible();
	await page.goto('/art?set=theme:two');
	await page.goto('/art?set=retro');
	await expect(page.locator('.samples svg').first()).toBeVisible();
	await page.goto('/art');
	await expect(page.locator('.samples svg').first()).toBeVisible();
});

test('signed out: refusals, passkeys and creating an account', async ({ page }) => {
	const a: Record<string, object> = { '/api/signin': { error: 'wrong password' }, '/api/signup': { error: 'that name is taken' }, '/api/passkey/begin': { error: 'no passkeys here' }, '/api/passkey/finish': { error: 'unknown passkey' } };
	await answer(page, a);
	await page.addInitScript(() => {
		const bin = new Uint8Array([1, 2]).buffer;
		let n = 0;
		navigator.credentials.get = async () => { if (n++) throw new DOMException('no', 'NotAllowedError'); return { id: 'k', rawId: bin, type: 'public-key', response: { clientDataJSON: bin, authenticatorData: bin, signature: bin } } as never; };
	});
	await page.goto('/#expired');
	await expect(page.getByText('Your session ended')).toBeVisible();
	await page.getByLabel('user name', { exact: true }).fill('ann');
	await page.getByLabel('password', { exact: true }).fill('x');
	await page.getByRole('button', { name: 'Sign in', exact: true }).click();
	await expect(page.getByRole('alert')).toHaveText('wrong password');
	const key = page.getByRole('button', { name: 'Sign in with a passkey' });
	await key.click();
	await expect(page.getByRole('alert')).toHaveText('no passkeys here');
	a['/api/passkey/begin'] = { ok: true, id: 'x', options: { challenge: 'AAEC' } };
	await key.click();
	await expect(page.getByRole('alert')).toHaveText('unknown passkey');
	await key.click();
	await expect(page.getByRole('alert')).toContainText('cancelled');
	await page.getByLabel('new user name').fill('ann');
	await page.getByRole('button', { name: 'Create account' }).click();
	await expect(page.getByRole('alert').last()).toHaveText('that name is taken');
	await page.goto('/help');
	await expect(page.getByText('to see help on playing')).toBeVisible();
	await page.goto('/help#help-start');
	await page.getByRole('searchbox').or(page.getByPlaceholder(/search|find/i)).first().fill('zzzz');
	await expect(page.getByText('Nothing matches "zzzz".')).toBeVisible();
	await page.goto('/subscribe');
	await expect(page.getByText('On this server everything is free')).toBeVisible();
	a['/api/guest'] = { error: 'too many guests' };
	await page.goto('/');
	await page.getByRole('button', { name: /tutorial|guest/i }).first().click();
	await expect(page.getByText('too many guests')).toBeVisible();
});

test('the games list filters by everything it offers', async ({ page }) => {
	await asDevUser(page, 'player1');
	const g = (i: number, more = {}) => ({ id: `g${i}`, name: `Game ${i}`, creator: i % 2 ? 'ann' : 'Bob', status: i % 2 ? 'running' : 'finished', visibility: i % 2 ? 'public' : 'invite', created: now - i * 1000, started: now - i * 900, last_turn_at: now - i * 100, turn: i, turns: i % 2 ? 44 : null,
		me: 'p1', my_move: !!(i % 2), quick: i === 1, solo: i === 2, seats: Array.from({ length: i + 1 }, (_, k) => ({ seat: k, kind: k ? 'ai' : 'open', user: k ? null : 'x', ai_level: 'balanced' })),
		map: { id: i % 2 ? 'frontier' : 'random', name: i % 2 ? 'The Frontier' : 'Mine' }, settings: { scenario: i % 2 ? 'standard' : 'space_gamer_2', turns: i % 2 ? 44 : null, deadline_days: i % 2 ? 3 : null, deadline_minutes: i % 2 ? null : 5, capture_the_flag: !(i % 2), disasters: i % 2 ? 'off' : 'normal' }, ...more });
	const list = [g(1), g(2), g(3), g(4)];
	await answer(page, { '/api/games': { mine: list, open: list.map((x) => ({ ...x, status: 'lobby', me: null, seats: x.seats.map((s) => ({ ...s, kind: 'open', user: null })) })), others: list } });
	await page.goto('/');
	for (const name of ['Your games', 'Open games you can join']) {
		await page.getByRole('button', { name: `Filter ${name}`, exact: true }).click();
		const box = page.getByRole('group', { name: `Filters for ${name}` });
		for (const s of await box.locator('select').all()) {
			const n = await s.locator('option').count();
			await s.selectOption({ index: n - 1 });
			await s.selectOption({ index: 1 });
			await s.selectOption({ index: 0 });
		}
		for (const b of await box.locator('.multi > button').all()) {
			await b.click();
			const ticks = box.locator('.list input');
			await ticks.last().check();
			await ticks.nth(1).check();
			await ticks.first().check();
			await expect(ticks.last()).not.toBeChecked();
			await b.click();
		}
		await box.getByRole('searchbox').fill('Game 1');
		const sort = page.getByLabel(`${name}: sort`);
		for (let i = 0; i < await sort.locator('option').count(); i++) await sort.selectOption({ index: i });
		await box.getByRole('searchbox').fill('nothing');
		await expect(page.getByText('No games match these filters.')).toBeVisible();
		await page.getByRole('button', { name: 'Clear filters' }).click();
	}
	await page.getByRole('button', { name: /^Your games \(/ }).click();
	await page.getByRole('button', { name: /^Your games \(/ }).click();
});

test('AWS: making games moves the weekly count on, and big games are for subscribers', async ({ page }) => {
	const w = await onAws(page, {});
	const o = await (await page.request.get('/api/options', { headers: { 'X-Dev-User': 'player1' } })).json();
	Object.assign(w.answers, { '/api/games': { ok: true, id: 'n1', mine: [], open: [] }, '/api/tutorials': {}, '/api/options': o, '/api/games/n1/start': { ok: true }, '/api/games/n1': { error: 'gone' }, '/api/g/n1/map': { error: 'gone' } });
	const loads = () => w.asked.filter((x) => x.path === '/api/me').length;
	await page.goto('/');
	await expect(page.getByText('Free account: one new game a week, up to 3 AIs')).toBeVisible();
	let before = loads();
	await page.getByRole('button', { name: 'Quick solo game' }).click();
	await expect(page).toHaveURL('/play/n1');
	await expect.poll(loads).toBeGreaterThan(before);
	w.me.plan.free_ai_seats = 2;
	await page.goto('/create');
	await expect(page.getByLabel('Turn time limit').locator('option', { hasText: 'minute' })).toHaveCount(0);
	before = loads();
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page).toHaveURL('/games/n1');
	await expect.poll(loads).toBeGreaterThan(before);
	await page.goto('/');
	await expect(page.getByLabel('AIs in a quick solo game')).toHaveValue('2');
	delete (w.answers as Record<string, unknown>)['/api/tutorials'];
	w.answers['/api/games'] = { error: 'sign in' };
	w.answers['/api/notices'] = {};
});

test('a guest: leaving asks first, and most pages are closed', async ({ page }) => {
	await page.goto('/');
	const a: Record<string, object> = { '/api/me': { user: { name: 'guest1', guest: true }, plan: null }, '/api/notices': {}, '/api/tutorials': {}, '/api/games': { mine: [], open: [] }, '/api/signout': { ok: true }, '/api/dev/users': {} };
	await answer(page, a);
	const said = dialogs(page, false, true);
	await page.goto('/maps');
	await expect(page.getByText('As a guest you can do the lessons only.', { exact: false }).first()).toBeVisible();
	await page.goto('/help');
	const leave = page.getByRole('button', { name: 'Leave' });
	await leave.click();
	await expect(leave).toBeVisible();
	a['/api/me'] = { user: null };
	await leave.click();
	await expect(leave).toHaveCount(0);
	expect(said[0]).toContain('you cannot come back');
});

test('a session that ends while playing asks to sign in again', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/themes');
	await page.route('**/api/themes/check', (r) => r.fulfill({ status: 401, json: { error: 'sign in first' } }));
	await page.getByRole('button', { name: 'New theme' }).click();
	await expect(page.getByText('Your session ended')).toBeVisible();
});

test('a new version offers itself, or loads by itself right after opening', async ({ page }) => {
	await page.clock.install();
	await page.addInitScript(() => {
		const sw = new EventTarget();
		Object.assign(sw, { controller: {}, register: async () => ({}), ready: new Promise(() => {}) });
		Object.defineProperty(navigator, 'serviceWorker', { value: sw });
	});
	await page.goto('/help');
	await expect(page.getByTestId('version')).toBeVisible();
	await page.clock.runFor(20_000);
	await page.evaluate(() => navigator.serviceWorker.dispatchEvent(new Event('controllerchange')));
	await expect(page.getByText('A new version of Sun Barons is ready.')).toBeVisible();
	await page.getByRole('button', { name: 'Reload' }).click();
	await expect(page.getByText('A new version of Sun Barons is ready.')).toHaveCount(0);
	const again = page.waitForEvent('load');
	await page.evaluate(() => navigator.serviceWorker.dispatchEvent(new Event('controllerchange')));
	await again;
	await expect(page.getByTestId('version')).toBeVisible();
});

test("a game's map that cannot be shown", async ({ page }) => {
	await asDevUser(page, 'player1');
	const id = (await page.locator('[data-game="Demo"]').first().getByRole('link', { name: 'Details' }).getAttribute('href'))!.split('/').pop()!;
	const real = await (await page.request.get('/api/maps/frontier', { headers: { 'X-Dev-User': 'player1' } })).json();
	const a: Record<string, object | null> = { [`/api/games/${id}/map`]: {}, '/api/maps/frontier': real };
	await answer(page, a);
	await page.goto(`/games/${id}`);
	const show = page.getByRole('button', { name: /show the map/i }), dlg = page.getByRole('dialog');
	await show.click();
	await expect(dlg).toContainText('numbered entry points');
	await dlg.getByRole('button', { name: 'Close' }).click();
	a['/api/maps/frontier'] = { ...real, builtin: false };
	await show.click();
	await expect(dlg.getByRole('alert')).toHaveText("This game's map cannot be shown.");
	await dlg.getByRole('button', { name: 'Close' }).click();
	a[`/api/games/${id}/map`] = null;
	await show.click();
	await expect(dlg.getByRole('alert')).toContainText('cannot be reached');
});

test('messages: read ones and dismissed announcements can be found again', async ({ page }) => {
	const w = await onAws(page, {});
	const msg = (id: number, kind: string, text: string, days: number, read: boolean, about: string | null = null) => ({ id, kind, text, about, time: now - days * 86400, read: read ? now : null });
	w.answers['/api/notices'] = { notices: [{ id: 9, kind: 'admin_message', text: 'Be kind.', time: now, warning: true }], system: [] };
	w.answers['/api/notices/dismiss'] = { ok: true };
	w.answers['/api/messages'] = { messages: [msg(1, 'message', 'Hello Ann', 10, true), msg(2, 'reply', 'Good idea', 3, true, 'More stars'), msg(3, 'warning', 'Be kind.', 0, false)],
		announcements: [{ id: 1, text: 'Welcome to Sun Barons', time: now - 20 * 86400, end: null, dismissed: true }, { id: 2, text: 'Down on Sunday', time: now - 86400, end: now + 86400, dismissed: false }] };
	await page.goto('/account');
	await page.getByRole('link', { name: 'Messages' }).click();
	const cards = page.locator('.msg'), type = page.getByLabel('type', { exact: true }), show = page.getByLabel('show', { exact: true });
	await expect(cards).toHaveCount(5);
	await expect(cards.first()).toContainText('Be kind.');                                   // the newest first
	await expect(cards.nth(2)).toContainText('About your feedback: “More stars”');
	await expect(cards.nth(1)).toContainText('shown until');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/mymessages.png` });
	await show.selectOption('read');
	await expect(cards).toHaveCount(3);
	await type.selectOption('announcement');
	await expect(cards).toHaveText([/Welcome to Sun Barons/]);
	await expect(cards).toContainText('dismissed');
	await show.selectOption('new');
	await expect(cards).toHaveText([/Down on Sunday/]);
	await type.selectOption('reply');
	await expect(page.getByText('None match.')).toBeVisible();
	await page.getByRole('button', { name: 'Clear filters' }).click();
	const day = (d: number) => new Date((now + d * 86400) * 1000).toLocaleDateString('sv');
	await page.getByLabel('From date', { exact: true }).fill(day(-12));
	await page.getByLabel('To date', { exact: true }).fill(day(-2));
	await expect(cards).toHaveCount(2);
	await expect(page.getByRole('status')).toHaveText('2 of 5');
	await page.getByRole('button', { name: 'Clear filters' }).click();
	(w.answers['/api/messages'] as { messages: { read: number }[] }).messages[2].read = now;
	await page.getByRole('button', { name: 'Got it' }).click();                              // the page follows
	await expect(cards.first()).toContainText('· read');
	w.answers['/api/messages'] = { messages: [], announcements: [] };
	await page.reload();
	await expect(page.getByText('None yet.')).toBeVisible();
	w.answers['/api/messages'] = { error: 'not now' };
	await page.reload();
	await expect(page.getByRole('alert')).toHaveText('not now');
	w.answers['/api/messages'] = null;
	await page.reload();
	await expect(page.getByRole('alert')).toContainText('cannot be reached');
});
