import { expect, test } from './fixtures.ts';
import { payFor, unfold } from './util.ts';
import { busy, colony, other, planet, pretendGame } from './pretend.ts';

// The game screen in situations that take many turns to reach (tests/e2e/pretend.ts makes up the server's answers).
test.beforeEach(({ page }) => void page.on('pageerror', (e) => { throw e; }));

test('colonies: held, conquered, sick and producing', async ({ page }) => {
	const p = await pretendGame(page, busy);
	await p.open();
	await page.getByRole('tab', { name: 'Colonies' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText('mineral-rich');
	await expect(panel).toContainText('conquered from Alp');
	await expect(panel).toContainText('held by Alp');
	await expect(panel).toContainText('plague (level 2, 3 more turn(s))');
	await expect(panel).toContainText('produces at the end of this turn');
	await panel.getByRole('button', { name: 'Vega' }).first().click();
	await expect(page.locator('[data-card="Vega"]')).toBeVisible();
	p.view.colonies = [];
	await page.reload();
	await expect(panel).not.toContainText('plague');
});

test('a star card with my ships over a colony I hold', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.view.guards = { star: 'Barnard', state: 'standing' };
	p.view.me.capital = { star: 'Alcor', planet: 0, carrier: null, fallen: null };
	await p.open();
	await page.evaluate(() => (location.hash = '#star=Alcor'));
	await page.reload();
	const card = page.locator('[data-card="Alcor"]');
	await expect(card).toContainText('★ Your capital, 20 million, shielded, 3 factories');
	await expect(card).toContainText('Alp colony');
	await expect(card).toContainText('your warships here can kill 5 million a turn');
	await card.getByLabel('Millions to kill').fill('99');
	await card.getByRole('button', { name: 'Plan' }).first().click();
	await expect(card).toContainText('5 planned');
	await card.getByLabel('Factories to destroy').fill('2');
	await card.getByRole('button', { name: 'Plan' }).click();
	await expect(card).toContainText('2 planned');
	await expect.poll(() => p.asked.filter((a) => a.path === 'orders').at(-1)?.body.orders.length).toBe(2);
	await card.getByLabel('Millions to kill').fill('');
	await card.getByRole('button', { name: 'Change' }).first().click();
	await expect(card).not.toContainText('5 planned');
	await card.getByLabel('Factories to destroy').fill('0');
	await card.getByRole('button', { name: 'Change' }).click();
	await expect(card).not.toContainText('planned');
	await card.getByRole('button', { name: 'Close' }).click();

	await page.locator('[data-star="Barnard"]').click();
	await expect(page.locator('[data-card="Barnard"]')).toContainText('Guarded by 5 neutral dreadnoughts');
	await expect(page.locator('[data-card="Barnard"]')).toContainText('No planets.');
	p.view.fleets = p.view.fleets.filter((f: { id: string }) => f.id !== 'b');
	await page.reload();
	await expect(card).toContainText('none are here now');
});

test('orders for a fleet at a star: colonize, rename, refuse', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.view.me.techs = ['unlimited_ship_communication'];
	await p.open();
	await page.getByRole('button', { name: /Fleet 'Settlers'/ }).click();
	const box = page.locator('[data-colonize]'), where = box.getByLabel('Where to land');
	await expect(box.getByTestId('planet-detail')).toContainText('Planet 1');
	await where.selectOption('p:2');
	await box.getByLabel('Colonists').fill('2');
	await box.getByRole('button', { name: 'Colonize' }).click();
	await expect(box).toContainText('Planned: land 2 on planet 3');
	// what is left can land elsewhere in the same turn
	await expect(box).toContainText('2 transports left');
	await expect(box.getByLabel('Colonists')).toHaveValue('2');
	await where.selectOption('w:sub_terran');
	await box.getByLabel('Colonists').fill('1');
	await box.getByRole('button', { name: 'Colonize' }).click();
	await expect(box).toContainText('land 1 on the best sub-terran planet found');
	await expect(box).toContainText('land 2 on planet 3');
	await expect(box).toContainText('1 transport left');
	await where.selectOption('p:4');
	await box.getByLabel('Colonists').fill('9');
	await box.getByRole('button', { name: 'Colonize' }).click();
	await expect(box).toContainText('land 1 on planet 5');
	await where.selectOption('p:0');
	await expect(box).toContainText('Every transport has a landing');
	await expect(box.getByRole('button', { name: 'Colonize' })).toBeDisabled();
	await expect.poll(() => p.asked.filter((a) => a.path === 'orders').at(-1)?.body.orders.map((x: { count: number; planet: number | null }) => [x.count, x.planet])).toEqual([[2, 2], [1, null], [1, 4]]);
	await where.selectOption('p:2');
	await box.getByLabel('Colonists').fill('1');
	await box.getByRole('button', { name: 'Change' }).click();
	await expect(box).toContainText('land 1 on planet 3');
	for (let i = 3; i; i--) {
		await expect(box.getByRole('button', { name: 'Cancel' })).toHaveCount(i);
		await box.getByRole('button', { name: 'Cancel' }).first().click();
	}
	await expect(box).not.toContainText('Planned');

	const names: (string | null)[] = [null, 'Pioneers', 'Pioneers'];
	page.on('dialog', (d) => { const n = names.shift(); return n == null ? d.dismiss() : d.accept(n); });
	await page.getByRole('button', { name: 'Rename' }).click();
	p.answers.rename = { ok: true, name: 'Pioneers' };
	await page.getByRole('button', { name: 'Rename' }).click();
	await expect(page.getByRole('status')).toContainText("Renamed to 'Pioneers'.");
	p.answers.rename = { error: 'that name is taken' };
	await page.getByRole('button', { name: 'Rename' }).click();
	await expect(page.getByRole('status')).toContainText('that name is taken');

	// a move: undo it, and one the server refuses
	await page.locator('[data-star="Barnard"]').click({ button: 'right' });
	await expect(page.getByText("Going to 'Barnard' (1 turn).")).toBeVisible();
	await expect(box).toContainText('it must arrive this turn');
	await page.getByRole('button', { name: 'Undo' }).click();
	await expect(page.getByText('No move order.')).toBeVisible();
	p.answers.route = { error: 'too far' };
	await page.locator('[data-star="Barnard"]').click();
	await page.locator('[data-send]').click();
	await expect(page.locator('[data-card="Barnard"]').getByRole('alert')).toContainText('too far');
	p.answers.orders = { ok: false, errors: [[0, 'no fuel'], 'too late'] };
	await where.selectOption('w:any');
	await box.getByRole('button', { name: 'Colonize' }).click();
	await expect(page.getByRole('alert').first()).toContainText('Your last change was not saved: no fuel; too late');
	await page.locator('[data-end]').click();
	await expect(page.getByRole('status')).toContainText('Your orders are not saved yet, so the turn was not ended. no fuel');
	await page.getByRole('button', { name: 'Dismiss' }).click();
	await expect(page.getByRole('status')).toHaveCount(0);
});

test('Capture the Flag: load the capital, carry it and land it', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.view.me.capital = { star: 'Alcor', planet: 0, carrier: null, fallen: null };
	await p.open();
	await page.getByRole('button', { name: /Fleet 'Settlers'/ }).click();
	await page.getByRole('button', { name: 'Load the capital onto this fleet' }).click();
	await expect(page.getByText('This fleet carries your capital.')).toBeVisible();
	await expect(page.getByText('Loading planned')).toBeVisible();
	await page.getByText('Loading planned').getByRole('button', { name: 'Cancel' }).click();
	await expect(page.getByText('This fleet carries your capital.')).toHaveCount(0);

	p.view.me.capital = { star: null, planet: null, carrier: 'a', fallen: null };
	await page.reload();
	await page.getByRole('button', { name: /Fleet 'Settlers'/ }).click();
	await page.getByRole('button', { name: 'Land the capital' }).click();
	await expect(page.getByText('Landing at planet 1 planned')).toBeVisible();
	await page.getByRole('tab', { name: 'More' }).click();
	await expect(page.getByText("travelling on fleet 'Settlers'")).toBeVisible();
	p.view.colonies = [];
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await page.reload();
	await page.getByRole('button', { name: /Fleet 'Settlers'/ }).click();
	await expect(page.getByText('Bring it to a star with one of your colonies')).toBeVisible();
});

test('the score, the ways to win and the players', async ({ page }) => {
	const p = await pretendGame(page, busy);
	Object.assign(p.view.me, { capital: { star: 'Alcor', planet: 0, carrier: null, fallen: null }, target: 'p7', advantage_text: 'your ships are fast' });
	p.view.guards = { star: 'Barnard', state: 'standing' };
	p.view.markets = { out: [], by: ['p7'] };
	p.view.score = { points: 1, terran: 0, sub_terran: 1, population: 20 };
	p.view.limits = { turns: null, win_conditions: [{ id: 'terran6', name: '6 terran planets' }, { id: 'pop500', name: '500 million people' }, { id: 'odd', name: 'Another way' }] };
	await p.open();
	await expect(page.getByTestId('status')).not.toContainText(' of ');
	await page.getByRole('tab', { name: 'More' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText('1 point:');
	await expect(panel).toContainText('No turn limit');
	await expect(panel).toContainText("your capital is at 'Alcor' planet 1");
	await expect(panel).toContainText('Your secret target: Alp');
	await expect(panel).toContainText('Barnard guards');
	await expect(panel).toContainText('500 million people');
	await expect(panel).toContainText('Your advantage: your ships are fast');
	await expect(panel).toContainText('1 player not met yet.');
	const alp = page.locator('[data-player="p7"]');
	const may = alp.getByLabel('May trade at my colonies');
	await expect(alp.locator('[data-market]')).toContainText('Does not let your traders in.');
	await expect(may).toBeChecked();
	await may.uncheck();
	await expect(alp.locator('[data-market]')).toContainText('from next turn no longer');
	await expect.poll(() => p.asked.filter((x) => x.path === 'orders').at(-1)?.body).toEqual({ orders: [{ type: 'market', player: 'p7', open: false }] });
	await page.screenshot({ path: test.info().outputPath('market.png') });
	await may.check();
	await expect(alp.locator('[data-market]')).not.toContainText('from next turn');
	await alp.getByRole('button', { name: 'Vega' }).click();
	await expect(page.locator('[data-card="Vega"]')).toBeVisible();
	await alp.getByLabel('Your private name for them').fill('Goats');
	await alp.getByLabel('Your private color for them').fill('#00ff00');
	p.answers.label = { error: 'that name is taken' };
	await alp.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByRole('status')).toContainText('that name is taken');
	p.answers.label = { ok: true };
	await alp.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByRole('status')).toContainText('Only you see this name and color.');
	expect(p.asked.filter((a) => a.path === 'label').at(-1)!.body).toEqual({ player: 'p7', name: 'Goats', color: '#00ff00' });
	await page.locator('[data-player="p8"]').getByRole('button', { name: 'Reset' }).click();
	await expect.poll(() => p.asked.filter((a) => a.path === 'label').at(-1)!.body).toEqual({ player: 'p8' });

	p.view.me.capital = { star: null, planet: null, carrier: null, fallen: 4 };
	p.view.guards = { star: 'Barnard', state: 'fallen' };
	p.view.players = p.view.players.slice(0, 2).concat(other('p9', 'Bee', { ai: true, met_turn: null }), other('p10', 'Dee', { met: false }), other('p11', 'Eee', { met: false }));
	await page.reload();
	await expect(panel).toContainText('Your capital fell on turn 4.');
	await expect(panel).toContainText('2 players not met yet.');
	p.view.players = p.view.players.slice(0, 2);
	await page.reload();
	await expect(panel).toContainText('You have met everyone.');
});

test('the chat: private messages, muting, removing and errors', async ({ page }) => {
	const p = await pretendGame(page, busy);
	const me = { id: 'p1', name: 'Bwbach', color: '#ffffff', me: true }, alp = { id: 'p7', name: 'Alp', color: '#ff8800', me: false };
	p.chat = { messages: [{ id: 1, turn: 1, kind: 'event', text: 'The game started.' }, { id: 2, turn: 2, from: alp, to: me, text: 'psst' }, { id: 3, turn: 2, from: me, to: null, text: 'hello' },
		{ id: 4, turn: 2, from: alp, to: null, text: '', deleted: true }], unread: 2, can_moderate: true, muted: ['p8'], can_post: true, private_to: [{ id: 'p7', name: 'Alp' }], max: 500 };
	await p.open();
	await expect(page.getByRole('tab', { name: 'Chat' }).locator('.badge')).toHaveText('2');
	await page.getByRole('tab', { name: 'Chat' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText('(comment removed)');
	await expect(panel.locator('[data-msg="2"]')).toContainText('Alp → Bwbach');
	await panel.getByRole('button', { name: 'mute', exact: true }).click();
	await expect.poll(() => p.asked.find((a) => a.path === 'chat_mute')?.body).toEqual({ player: 'p7', on: true });
	await panel.getByRole('button', { name: 'unmute' }).click();
	let yes = false;
	page.on('dialog', (d) => (yes ? d.accept() : d.dismiss()));
	await panel.locator('[data-msg="2"]').getByRole('button', { name: 'remove' }).click();
	expect(p.asked.some((a) => a.path === 'chat_delete')).toBe(false);
	yes = true;
	await panel.locator('[data-msg="2"]').getByRole('button', { name: 'remove' }).click();
	await expect.poll(() => p.asked.find((a) => a.path === 'chat_delete')?.body).toEqual({ id: 2 });
	await panel.getByRole('button', { name: 'Send' }).click();                      // nothing typed: nothing sent
	await panel.getByLabel('Send to').selectOption('p7');
	const text = panel.getByLabel('Message');
	await text.fill('hi');
	await text.press('Shift+Enter');
	p.answers.chat_post = { error: 'too many messages' };
	await text.press('Enter');
	await expect(panel.getByRole('alert')).toContainText('too many messages');
	expect(p.asked.filter((a) => a.path === 'chat_post')).toHaveLength(1);
	p.chat = { ...p.chat, messages: [], can_post: false, muted: [] };
	await page.reload();
	await expect(panel).toContainText('No messages yet.');
	await expect(panel).toContainText('no longer post');
	p.answers.chat = {};
	await page.reload();
	await expect(panel).toContainText('Loading the chat…');
});

test('research at every stage, and a full history', async ({ page }) => {
	const p = await pretendGame(page, busy);
	const t = (id: string, status: string, more = {}) => ({ id, level: 1, effect: 'better ships', base_cost: 20, cost: 20, paid: 0, halved: false, by_colony: [], status, ...more });
	Object.assign(p.view.research, { owned: ['speed_3'], conquered_techs: ['cruiser_tech'] });
	p.view.research.tracks = { ship_speed: [t('speed_3', 'owned'), t('speed_4', 'in_progress', { paid: 5, by_colony: [{ star: 'Alcor', planet: 0, paid: 5 }] }), t('speed_5', 'locked', { needs: 'speed 4' })],
		warships: [t('cruiser_tech', 'available', { cost: 10, halved: true })], shipboard: [t('extended_ship_range', 'available')], technology: [t('industrial_technology', 'available', { effect: null })] };
	p.report = { turns: [{ turn: 4, events: [{ type: 'production', star: 'Alcor', planet: 0, growth: 1, ip: 2, spent: 2 }] }, { turn: 3, events: [] },
		{ turn: 2, events: [{ type: 'arrived', fleet: 'a', name: 'Settlers', star: 'Alcor' }, { type: 'arrived', fleet: 'b', name: 'Guard', star: 'Alcor' }] }] };
	await p.open();
	await page.getByRole('tab', { name: 'Research' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText('1 owned. Usable at conquered colonies');
	await expect(panel).toContainText('5/20 EDP');
	await expect(panel).toContainText('(half price)');
	await expect(panel.getByRole('heading', { level: 3 })).toHaveText(['Technology', 'Ship speed', 'Warships', 'Shipboard']);        // (Technology: a game from before)
	await expect(panel.locator('[data-fold="card:ship_speed"] > summary')).toContainText('1 of 3 owned, 1 in progress');
	await expect(panel.locator('details.fold[open]')).toHaveCount(1);               // the one with something being paid for
	await unfold(panel);
	for (const d of await panel.locator('details.tech > summary').all()) await d.click();
	await expect(panel).toContainText('Needs speed 4.');
	await panel.locator('details.tech > summary').first().click();
	await page.getByRole('tab', { name: 'History' }).click();
	await expect(panel).toContainText('(1 item)');
	await expect(panel).toContainText('(quiet)');
	await panel.getByText('(2 items)').click();
	await expect(panel).toContainText("Fleet 'Guard' arrived at 'Alcor'.");
	await panel.getByText('(2 items)').click();
	p.view.research = null;
	await page.getByRole('tab', { name: 'Research' }).click();
	await page.reload();
	await expect(panel).toContainText('None');
});

test('the end of a game, for a winner, two winners and nobody', async ({ page }) => {
	const p = await pretendGame(page, busy);
	const row = (player: string, more = {}) => ({ player, name: player, place: 1, color: '#fff', winner: false, points: 3, terran: 1, sub_terran: 0, population: 5, user: player, ...more });
	p.view.phase = 'finished';
	p.view.result = { turn: 9, reason: 'turns', winners: ['p1'], table: [row('p1', { name: 'Bwbach', winner: true, display: 'Ann' }), row('p7', { name: 'Alp', ai_level: 'balanced', note: 'left' }), row('p8', { user: null, ai_level: 'cowardly' })] };
	await p.open();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText('Bwbach won');
	await expect(panel).toContainText('Bwbach (you)');
	await expect(panel).toContainText('p7, then AI (balanced) · left');
	await expect(page.locator('[data-end]')).toBeDisabled();
	await page.getByRole('button', { name: /Fleet 'Guard'/ }).click();
	await expect(page.getByRole('button', { name: 'Rename' })).toHaveCount(0);
	p.view.result = { ...p.view.result, winners: ['p1', 'p7'] };
	await page.reload();
	await expect(panel).toContainText('Bwbach and Alp share the win');
	p.view.result = { ...p.view.result, winners: [], reason: 'odd' };
	await page.reload();
	await expect(panel).toContainText('Nobody won');
	p.view.result = null;
	await page.reload();
	await expect(panel).toContainText('The game is over.');
});

test('leaving a game: removed players look on, and resigning asks first', async ({ page }) => {
	const p = await pretendGame(page, busy);
	Object.assign(p.view.me, { left: 'kicked', status: 'kicked' });
	await p.open();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText('were removed from (missed the time limit)');
	await expect(panel).toContainText('Your empire is frozen or removed.');
	Object.assign(p.view.me, { left: 'resigned', status: 'active', ai_level: 'balanced' });
	await page.reload();
	await expect(panel).toContainText('An AI (balanced) plays your empire now.');
	Object.assign(p.view.me, { ai_level: null });
	await page.reload();
	await expect(panel).toContainText('You resigned from this game.');
	Object.assign(p.view.me, { left: null });
	p.view.game.kicked_policy = 'odd';
	await page.getByRole('tab', { name: 'More' }).click();
	await page.reload();
	let yes = false;
	const said: string[] = [];
	page.on('dialog', (d) => { said.push(d.message()); return yes ? d.accept() : d.dismiss(); });
	await page.getByRole('button', { name: 'Resign…' }).click();
	expect(said[0]).toContain("the game's rule for leaving players applies");
	yes = true;
	p.answers.resign = { error: 'not now' };
	await page.getByRole('button', { name: 'Resign…' }).click();
	await expect(page.getByRole('status')).toContainText('not now');
});

test('ending a turn: production not submitted, waiting, refused and skipped turns', async ({ page }) => {
	const p = await pretendGame(page, busy);
	const c = (star: string, planet: number, more = {}) => ({ star, planet, type: 'terran', population: 20, growth: 0, capacity: 60, mineral_rich: false, factories: 0, missile_bases: 0, shield: false,
		conquered: false, besieged: false, pays_ip: true, ip: 20, can_emigrate: true, population_after_growth: 20, bonus_limit: 3, techs: [], ship_options: ['scout', 'cruiser', 'odd_ship'],
		installation_options: ['factory', 'missile_base', 'odd_base'], research: [{ id: 'speed_3', cost: 15, paid: 5 }, { id: 'cruiser_tech', cost: 10, paid: 0 }], ...more });
	const P = p.view.production;
	P.production_turn = 5;
	P.colonies = [c('Alcor', 0, { mineral_rich: true, growth: 2, factories: 3, missile_bases: 1, shield: true }),
		c('Vega', 0, { conquered: true, besieged: true, pays_ip: false, ip: 0, can_emigrate: false, ship_options: [], techs: ['industrial_technology'] })];
	P.costs.ships.odd_ship = { cost: 1, pair: null, mobile: true };
	P.costs.requires.ships.odd_ship = null;
	P.costs.installations.odd_base = 1;
	P.costs.requires.installations.odd_base = null;
	await p.open();
	const dlg = page.getByRole('dialog');
	await expect(dlg).toContainText('no technology yet');
	const alcor = dlg.locator('[data-colony="Alcor#0"]');
	await expect(dlg.locator('[data-colony]')).toHaveCount(1);
	await expect(dlg.locator('[data-idle]')).toHaveText('Nothing to spend: Vega 1 (recently conquered).');
	await unfold(dlg);
	await alcor.getByLabel('Emigrants (millions)').fill('3');
	await expect(alcor).toContainText('→ 4 transports (1 bonus)');
	await payFor(alcor, 'cruiser_tech', 10);
	await expect(alcor).toContainText("unlocked by this plan's research");
	await expect(dlg).toContainText('This plan adds: cruiser tech');
	await alcor.getByLabel('Scouts').fill('9');
	await expect(alcor.getByLabel('Scouts')).toHaveValue('2');                    // 6 of the 20 are left
	await expect(alcor).toContainText('19 out of 20 allocated');
	await payFor(alcor, 'cruiser_tech', 0);
	p.answers.production = { errors: ['too much spent'] };
	page.once('dialog', (d) => d.accept());                                       // (1 EDP or more is left)
	await dlg.locator('[data-submit-production]').click();
	await expect(dlg.getByRole('alert')).toContainText('too much spent');
	await dlg.getByRole('button', { name: 'Close' }).click();
	await expect(page.getByTestId('production')).toContainText('2 colonies produce');

	let yes = false;
	page.on('dialog', (d) => (yes ? d.accept() : d.dismiss()));
	const end = page.locator('[data-end]'), note = page.getByRole('status');
	await end.click();
	await page.getByRole('button', { name: 'Force turn' }).click();
	expect(p.asked.some((a) => a.path === 'end_turn' || a.path === 'force_turn')).toBe(false);
	yes = true;
	p.answers.end_turn = { ok: true, resolved: false, waiting: ['p7'] };
	await end.click();
	await expect(note).toContainText('Turn ended. Waiting for Alp.');
	p.view.production.colonies = P.colonies.slice(0, 1);
	p.view.production.submitted = true;
	p.view.production.order = [{ star: 'Alcor', planet: 0, emigrate: 3, ships: { scout: 1, corvette: 0 }, installations: { factory: 1 }, research: { speed_3: 4, cruiser_tech: 0 } }];
	p.answers.end_turn = { ok: true, resolved: false };
	await end.click();
	await expect(note).toContainText('Waiting for the others.');
	await expect(page.getByTestId('production')).toContainText('3 emigrate');
	p.answers.end_turn = { ok: false, error: 'the game is paused' };
	await end.click();
	await expect(note).toContainText('the game is paused');
	p.answers.end_turn = { ok: true, resolved: true, turn: 8, auto_skipped: 2 };
	await end.click();
	await expect(note).toContainText('2 more turns were skipped automatically');
	p.answers.end_turn = { ok: true, resolved: true, turn: 8, auto_skipped: 1 };
	await end.click();
	await expect(note).toContainText('1 more turn was skipped');
	p.view.production.colonies = [];
	p.view.production.submitted = false;
	await page.reload();
	await expect(page.getByTestId('production')).toHaveCount(0);
});

test('waiting for others: the turn, the chat and the clock move on by themselves', async ({ page }) => {
	await page.clock.install();
	const p = await pretendGame(page, busy);
	Object.assign(p.view.game, { ready: true, waiting: ['p7'] });
	p.view.me.range = null;
	await p.open();
	await expect(page.getByTestId('status')).toContainText('range unlimited · turn ended, waiting for Alp');
	await expect(page.locator('[data-end]')).toHaveText('Turn ended');
	p.chat = { ...p.chat, unread: 2 };
	await page.clock.runFor(61_000);
	await expect(page.getByRole('status')).toContainText('New chat messages (2).');
	p.view.turn = 6;
	p.view.game.waiting = [];
	await page.clock.runFor(61_000);
	await expect(page.getByRole('status')).toContainText('It is now turn 6.');
	await expect(page.getByTestId('status')).toContainText('waiting for the others');
	p.view.game.deadline = Date.now() / 1000 + 200;
	Object.assign(p.view.game, { ready: false });
	p.view.game.settings.deadline_minutes = 5;
	await page.reload();
	await expect(page.getByTestId('time-left')).toBeVisible();
	p.view.turn = 7;
	await page.clock.runFor(400_000);
	await expect(page.getByRole('status')).toContainText('Time is up. It is now turn 7.');
});

test('a game that cannot be opened says why', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.answers.view = { error: 'you are not in this game' };
	const href = `/play/${p.view.game_id}`;
	await page.goto(href);
	await expect(page.getByText('you are not in this game')).toBeVisible();
	delete p.answers.view;
	p.answers.map = { error: 'no such map' };
	await page.goto(href);
	await expect(page.getByText('no such map')).toBeVisible();
	p.answers.map = null;
	await page.goto(href);
	await expect(page.getByText('cannot be reached')).toBeVisible();
	await page.getByRole('link', { name: 'Back to your games' }).click();
	await expect(page).toHaveURL('/');
});

test('the map: drag, wheel, zoom buttons, tapping fleets and empty space', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.view.systems.push({ name: 'Nowhere', planets: [planet(0)] });
	p.view.colonies.push(colony('Nowhere', 0));
	await p.open();
	const svg = page.locator('.map svg').first(), box = (await svg.boundingBox())!;
	const view = () => page.locator('[data-star="Alcor"]').getAttribute('transform');
	const at = await view();
	await page.mouse.move(box.x + 200, box.y + 200);
	await page.mouse.wheel(0, -200);
	await page.mouse.wheel(0, 200);
	await page.mouse.move(box.x + 200, box.y + 150);
	await page.mouse.down();
	await page.mouse.move(box.x + 260, box.y + 190, { steps: 4 });
	await page.mouse.up();
	expect(await view()).not.toBe(at);
	await page.getByRole('button', { name: 'Zoom in' }).click();
	await page.getByRole('button', { name: 'Zoom out' }).click();
	await page.getByRole('button', { name: /fit|whole/i }).first().click();
	const tap = (sel: string) => page.locator(sel).first().click({ force: true });
	await tap('[data-fleet="a"]');
	await expect(page.getByRole('button', { name: /Fleet 'Settlers'/ })).toHaveAttribute('aria-pressed', 'true');
	await tap('[data-fleet="a"]');
	await expect(page.getByRole('button', { name: /Fleet 'Settlers'/ })).toHaveAttribute('aria-pressed', 'false');
	await page.locator('[data-star="Barnard"]').click({ button: 'right' });
	await expect(page.getByRole('status')).toContainText('Select one of your fleets first');
	await page.locator('[data-star="Barnard"]').click();
	await expect(page.locator('[data-card="Barnard"]')).toBeVisible();
	await page.mouse.click(box.x + 8, box.y + box.height - 8);
	await expect(page.locator('[data-card]')).toHaveCount(0);
});

test('on a phone: pinch, long press, and the sheet', async ({ browser }) => {
	const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true });
	const page = await ctx.newPage();
	const p = await pretendGame(page, busy);
	await p.open();
	const touch = (type: string, id: number, x: number, y: number, sel = '.map svg') =>
		page.locator(sel).first().dispatchEvent(type, { pointerId: id, pointerType: 'touch', clientX: x, clientY: y, bubbles: true, button: 0, isPrimary: id === 1 });
	const at = await page.locator('[data-star="Alcor"]').getAttribute('transform');
	await page.evaluate(() => { Element.prototype.setPointerCapture = () => {}; });      // made-up pointers cannot be captured
	await touch('pointerdown', 1, 100, 200);
	await touch('pointerdown', 2, 200, 200);
	await touch('pointermove', 1, 80, 200);
	await touch('pointermove', 2, 260, 200);
	await touch('pointerup', 2, 260, 200);
	await touch('pointerup', 1, 80, 200);
	await touch('pointermove', 5, 80, 200);
	expect(await page.locator('[data-star="Alcor"]').getAttribute('transform')).not.toBe(at);
	await page.getByRole('button', { name: /Fleet 'Guard'/ }).click();
	await touch('pointerdown', 1, 100, 200, '[data-star="Barnard"]');
	await expect(page.getByRole('status')).toContainText("Fleet 'Guard' is going to 'Barnard'.");
	await touch('pointerup', 1, 100, 200);

	const sheet = page.getByRole('complementary', { name: 'Game panels' }), handle = page.getByRole('separator', { name: 'Drag to resize' });
	const pull = async (dy: number) => {
		await handle.dispatchEvent('pointerdown', { pointerId: 9, clientY: 500, bubbles: true });
		await handle.dispatchEvent('pointerup', { pointerId: 9, clientY: 500 + dy, bubbles: true });
	};
	await pull(0);
	await expect(sheet).toHaveClass(/full/);
	await pull(0);
	await expect(sheet).toHaveClass(/half/);
	await pull(-50);
	await expect(sheet).toHaveClass(/full/);
	await pull(50);
	await pull(50);
	await expect(sheet).toHaveClass(/min/);
	await page.getByRole('tab', { name: 'Stars' }).click();
	await expect(sheet).toHaveClass(/half/);
	await pull(50);
	await pull(0);
	await expect(sheet).toHaveClass(/half/);
	await handle.dispatchEvent('pointerup', { pointerId: 9, clientY: 1, bubbles: true });
	await ctx.close();
});

test('the Stars tab knows owners, free planets and the nearest', async ({ page }) => {
	const p = await pretendGame(page, busy);
	await p.open();
	await page.getByRole('button', { name: /Fleet 'Guard'/ }).click();
	await page.getByRole('tab', { name: 'Stars' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText('colonies: you, Alp');
	await expect(panel).toContainText('no planets');
	await panel.getByLabel('Nearest to the selected fleet first').check();
	await expect(panel.locator('[data-star-row]').first()).toHaveAttribute('data-star-row', 'Alcor');
	await panel.locator('[data-star-row="Alcor"] button.more').click();
	await expect(panel).toContainText('[yours, 20 million]');
	await expect(panel).toContainText('[Alp]');
	await panel.locator('[data-star-row="Alcor"] button.more').click();
	await panel.getByRole('button', { name: 'Explored', exact: true }).click();
	await expect(panel.locator('[data-star-row]')).toHaveCount(3);
	for (const b of await panel.locator('button[aria-pressed]').all()) await b.click();
	await expect(panel.locator('[data-star-row="Barnard"]')).toHaveCount(0);
});

test('fleets: standing orders, dragging ships between fleets, enemies seen', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.view.fleets[1].standing = { colony_attack: { attack: true, stop_after: 2 }, withdraw: { mode: 'never' } };
	await p.open();
	await expect(page.getByRole('tabpanel')).toContainText('Enemy ships seen (2)');
	await page.getByRole('button', { name: /Fleet 'Guard'/ }).click();
	const st = page.getByRole('tabpanel');
	await st.locator('[data-fleet-standing] > summary').click();
	for (const v of ['no', 'yes', 'stop']) await st.getByLabel('Colonies').selectOption(v);
	await st.getByRole('spinbutton', { name: 'N' }).fill('3');
	for (const v of ['never', 'ratio', 'rounds']) await st.getByLabel('Withdraw').selectOption(v);
	await st.getByLabel('In battle').selectOption('weakest');
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();
	const dlg = page.getByRole('dialog');
	await expect(dlg.locator('[data-col="a"]')).toBeVisible();
	await dlg.locator('[data-col="b"]').getByRole('button', { name: /cruiser/ }).dragTo(dlg.locator('[data-col="a"]'));
	await expect(dlg.locator('[data-col="a"]')).toContainText('cruiser');
	await dlg.locator('[data-col="a"]').getByRole('button', { name: /transport/ }).dragTo(dlg.locator('[data-col="add"]'));
	p.answers.reorganize = { ok: false, errors: [[0, 'a fleet needs a name'], 'try again'] };
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await expect(dlg.getByRole('alert')).toContainText('a fleet needs a name; try again');
	p.answers.reorganize = { ok: false, error: 'the turn is over' };
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await expect(dlg.getByRole('alert')).toContainText('the turn is over');
	p.view.fleets = [];
	await page.reload();
	await expect(st).toContainText('You have no fleets.');
});

test('the opening purchase explains a refusal; settings and help close with Escape', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.view.phase = 'opening';
	p.view.opening = { ip: 25 };
	p.view.research.available = [{ id: 'speed_3', level: 1, cost: 15, paid: 0, effect: 'faster' }, { id: 'cruiser_tech', level: 1, cost: 35, paid: 0, effect: null }];
	await p.open();
	const dlg = page.getByRole('dialog');
	await dlg.getByLabel(/speed 3/).fill('4');
	await dlg.getByLabel(/speed 3/).fill('');
	p.answers.opening = { errors: ['more than you have'] };
	await dlg.getByRole('button', { name: /Buy|purchase/i }).click();
	await expect(dlg.getByRole('alert')).toContainText('more than you have');
	p.answers.opening = { ok: true };
	await dlg.getByRole('button', { name: /Buy|purchase/i }).click();
	await expect(page.getByRole('status')).toContainText('Purchase made.');
	p.view.phase = 'orders';
	p.view.opening = null;
	p.view.game.settings = null;
	await page.reload();
	await page.getByRole('button', { name: 'Game settings' }).click();
	await expect(dlg).toContainText('Not known for this game.');
	await page.keyboard.press('a');
	await page.keyboard.press('Escape');
	await expect(dlg).toHaveCount(0);
	await page.getByRole('button', { name: 'Help' }).click();
	await page.keyboard.press('Escape');
	await expect(dlg).toHaveCount(0);
	await page.getByRole('button', { name: 'Help' }).click();
	await page.locator('.overlay').click({ position: { x: 3, y: 3 } });
	await expect(dlg).toHaveCount(0);
});

test('the tutorial restarts, and a refused step explains itself', async ({ page }) => {
	const p = await pretendGame(page, busy);
	p.view.game.tutorial = { lesson: 'first', name: 'First steps', step: 0, steps: [{ id: 'a', do: 'read', title: 'Look', text: 'Look around.' }, { id: 'b', do: 'read', title: 'More', text: 'More.' }] };
	await p.open();
	await page.getByRole('tab', { name: 'More' }).click();
	const said: string[] = [];
	let yes = false;
	page.on('dialog', (d) => { said.push(d.message()); return yes ? d.accept() : d.dismiss(); });
	const again = page.getByRole('button', { name: 'Restart the tutorial' });
	await again.click();
	expect(said).toHaveLength(1);
	yes = true;
	await page.route('**/api/tutorial', (r) => r.fulfill({ json: { ok: true, id: p.view.game_id } }));
	const load = page.waitForEvent('load');
	await again.click();
	await load;
	await page.getByRole('button', { name: 'Hide' }).click();
	await page.getByRole('button', { name: 'Show', exact: true }).click();
});

test('small things on the game screen', async ({ page }) => {
	const p = await pretendGame(page, busy);
	// orders the server already holds, among them kinds this screen only passes on
	p.view.pending = [{ type: 'move', fleet_id: 'b', destination: 'Barnard' }, { type: 'debark', fleet_id: 'a', count: 2 }, { type: 'debark', fleet_id: 'a', count: 1, planet: 2 }, { type: 'load_capital', fleet_id: 'a' }];
	p.view.game.settings.deadline_minutes = null;
	p.view.game.deadline = Date.now() / 1000 + 90000;
	p.view.game.notices = 0;
	p.view.limits.win_conditions = [{ id: 'terran10', name: '10 terran planets' }];
	p.view.systems[0].planets = [];
	p.view.fleets.push({ ...p.view.fleets[0], id: 'e', name: 'Away', at: null, pos: [2, 2], ships: { scout: 1 } }, { ...p.view.fleets[0], id: 'n', name: 'New', at: null, pos: null, ships: { scout: 1 } });
	await page.evaluate(() => { localStorage.setItem('art', 'parchment'); localStorage.setItem('textScale', '1.2'); });
	await p.open();
	await page.getByRole('button', { name: /Fleet 'Settlers'/ }).click();
	await expect(page.locator('[data-colonize]')).toContainText('Planned: land 2 on the best');
	await expect(page.locator('[data-colonize]')).toContainText('Planned: land 1 on planet 3');
	await page.getByRole('button', { name: /Fleet 'Away'/ }).click();
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();
	const dlg = page.getByRole('dialog');
	await expect(dlg).toContainText('at (2.0, 2.0)');
	await dlg.locator('[data-col="add"]').click();
	await dlg.getByRole('button', { name: 'Apply now' }).click();                         // nothing moved: just closes
	await expect(dlg).toHaveCount(0);
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();
	await page.locator('.overlay').click({ position: { x: 3, y: 3 } });
	await expect(dlg).toHaveCount(0);
	await page.getByRole('button', { name: /Fleet 'Guard'/ }).click();
	const box = (await page.locator('.map svg').first().boundingBox())!;
	p.answers.route = { ok: true, route: [], stops: [] };
	await page.mouse.click(box.x + box.width / 2 + 9, box.y + box.height / 2 + 13, { button: 'right' });
	await expect(page.getByRole('status')).toContainText('is going to');
	await page.locator('[data-star="Vega"]').click();
	await page.locator('[data-star="Vega"]').click();
	await expect(page.locator('[data-card]')).toHaveCount(0);
	await page.locator('[data-fleet="y"]').click({ force: true });
	await page.locator('[data-fleet="x"]').click({ force: true });
	await page.getByRole('tab', { name: 'More' }).click();
	await expect(page.getByRole('tabpanel')).toContainText('10 terran planets');
	// the server goes away: the turn does not end
	await page.getByRole('tab', { name: 'Fleets' }).click();
	p.answers.orders = null;
	await page.getByRole('button', { name: 'Stop here' }).click();
	await page.locator('[data-end]').click();
	await expect(page.getByRole('status')).toContainText('The server cannot be reached.');
	p.answers.orders = { ok: false, error: 'the game is over' };
	await page.locator('[data-end]').click();
	await expect(page.getByRole('status')).toContainText('the game is over');
});

test('bioweapons: the plagues I hold, a release, a project with a delay, standing orders', async ({ page }) => {
	const p = await pretendGame(page, (v) => {
		busy(v);
		v.game.options.bioweapons = true;
		v.plagues = { hand: [{ id: 'p1-1', against: 'alp', level: 2, hard: false, delay: 4 }, { id: 'p1-2', against: 'human', level: 1, hard: true, delay: 0 }], delay: {}, chance: { alp: 40 }, delays: [0, 2, 4, 6, 8] };
		v.research = { ...v.research, tracks: { ...v.research.tracks, projects: [{ id: 'plague_alp', level: 1, effect: 'one try', base_cost: 10, cost: 10, paid: 0, halved: false, by_colony: [], status: 'available' }] } };
		v.production = { ...v.production, techs: ['xenobiology'], order: null, submitted: false, colonies: [{ star: 'Alcor', planet: 0, type: 'terran', capacity: 60, mineral_rich: false, population: 20, growth: 4, population_after_growth: 24,
			factories: 0, missile_bases: 0, adv_missile_bases: 0, shield: false, conquered: false, besieged: false, ip: 24, pays_ip: true, bonus_limit: 5, research_cap: null, emigrate_step: 1, can_emigrate: true,
			ships: [], installations: [], ship_options: [], installation_options: [], techs: [], research: [{ id: 'plague_alp', track: 'projects', level: 1, cost: 10, paid: 0, effect: '', halved: false }], factory_limit: 0, factory_cost: 4 }] };
	});
	await p.open();
	const col = page.locator('[data-colony="Alcor#0"]');
	await unfold(col);
	await payFor(col, 'plague_alp', 0);
	await expect(col).toContainText('a try works in 40% of cases');
	await col.getByLabel('EDP for').fill('10');
	await col.getByLabel('Breaks out').selectOption('4');
	page.once('dialog', (d) => d.accept());
	await page.locator('[data-submit-production]').click();
	await expect.poll(() => p.asked.filter((a) => a.path === 'production').at(-1)?.body.colonies).toEqual([{ star: 'Alcor', planet: 0, research: { plague_alp: 10 }, delays: { plague_alp: 4 } }]);

	await page.getByRole('tab', { name: 'Research' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel.locator('[data-plagues]')).toContainText('level 2 against Alp, breaks out after about 4 turns');
	await expect(panel.locator('[data-plagues]')).toContainText('level 1 against Humans, hard to cure');
	await expect(panel).toContainText('Alp 40%');
	await expect(panel).toContainText('Plague projects');

	await page.locator('[data-star="Alcor"]').click();
	const card = page.locator('[data-card="Alcor"]'), pick = card.getByLabel('Release a plague');
	await expect(pick).toHaveCount(1);                                             // only at the Alp's planet, and only the one made for them
	await expect(pick.locator('option')).toHaveCount(2);
	await pick.selectOption('p1-1');
	await expect(card).toContainText("after this turn's fighting");
	await expect.poll(() => p.asked.filter((a) => a.path === 'orders').at(-1)?.body.orders).toEqual([{ type: 'release', star: 'Alcor', planet: 1, plague: 'p1-1' }]);
	await pick.selectOption('');
	await expect.poll(() => p.asked.filter((a) => a.path === 'orders').at(-1)?.body.orders).toEqual([]);

	await page.getByRole('tab', { name: 'More' }).click();
	await page.getByLabel('Scouts of others at my colonies').selectOption('forbid');
	await page.getByLabel(/Quarantine/).check();
	await page.getByRole('button', { name: 'Use these orders' }).click();
	await expect.poll(() => p.asked.filter((a) => a.path === 'orders').at(-1)?.body.orders[0]).toMatchObject({ type: 'standing', visitors: 'forbid', quarantine: true });
});

test('enhanced life support: how many are aboard, landing people instead of ships', async ({ page }) => {
	const p = await pretendGame(page, (v) => {
		busy(v);
		v.me.techs = ['life_support_2'];
		v.fleets[0] = { ...v.fleets[0], ships: { transport: 3 }, loads: { transport: [8, 8, 3] } };
	});
	await p.open();
	await page.getByRole('button', { name: /Fleet 'Settlers'/ }).click();
	await expect(page.getByRole('tabpanel')).toContainText('(19 million aboard)');
	const box = page.locator('[data-colonize]');
	await expect(box).toContainText('3 transports, 19 million colonists: 8, 8, 3');
	await expect(box.getByLabel('Colonists')).toHaveValue('19');
	await box.getByLabel('Where to land').selectOption('p:2');
	await box.getByLabel('Colonists').fill('12');
	await box.getByRole('button', { name: 'Colonize' }).click();
	await expect(box).toContainText('7 million people left');
	await expect.poll(() => p.asked.filter((a) => a.path === 'orders').at(-1)?.body.orders).toEqual([{ type: 'debark', fleet_id: 'a', count: 12, planet: 2, want: null }]);
});
