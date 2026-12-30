import { expect, type Page } from './fixtures.ts';
import { asDevUser } from './util.ts';

// A game screen with answers made up by the test: rare situations (a carried capital, a plague, a full history) without
// playing until they happen. The map and the frame of the view are the real demo game's; the test changes the rest.
type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
export type Pretend = { view: Json; chat: Json; report: Json; answers: Record<string, Json | null>; asked: { path: string; body: Json }[]; open: () => Promise<void> };

/** `answers[path]` is what a POST (or another GET) to the game replies; null: the server cannot be reached. */
export async function pretendGame(page: Page, change: (v: Json) => void, user = 'player1'): Promise<Pretend> {
	await asDevUser(page, user);
	const href = await page.locator('[data-game="Demo"]').first().getByRole('link', { name: 'Play' }).getAttribute('href');
	const id = href!.split('/').pop()!;
	const mine = await (await page.request.get(`/api/g/${id}/game`, { headers: { 'X-Dev-User': user } })).json();
	const seen = await (await page.request.get(`/engine/runs/${id}/view`, { headers: { Authorization: `Bearer ${mine.pass}` } })).json();
	const view = { ...seen, game: { ...mine.game, ready: seen.ready, waiting: seen.waiting } };
	const p: Pretend = {
		view, asked: [], answers: {}, report: { turns: [] },
		chat: { messages: [], unread: 0, can_moderate: false, muted: [], can_post: true, private_to: [], max: 500 },
		open: async () => {
			await page.goto(href!);
			await expect(page.getByTestId('status')).toContainText('Turn');
		}
	};
	change(view);
	await page.route(new RegExp(`/(api/g|engine/runs)/${id}/`), async (r) => {
		const path = new URL(r.request().url()).pathname.split('/').pop()!, body = r.request().postDataJSON() ?? {};
		p.asked.push({ path, body });
		if (path in p.answers) return p.answers[path] === null ? r.abort() : r.fulfill({ json: p.answers[path] });
		if (path === 'game') return r.fulfill({ json: { pass: mine.pass, seat: mine.seat, game: { ...p.view.game, turn: p.view.turn, phase: p.view.phase } } });
		if (path === 'view') return r.fulfill({ json: { ...p.view, ready: p.view.game.ready, waiting: p.view.game.waiting } });
		if (path === 'chat') return r.fulfill({ json: p.chat });
		if (path === 'report') return r.fulfill({ json: { steps: 1, events: [...p.report.turns].reverse() } });
		if (path === 'orders') return r.fulfill({ json: { ok: true } });
		if (path === 'route') return r.fulfill({ json: { ok: true, route: [], stops: [[0, 0]] } });
		return r.request().method() === 'GET' || path === 'map' ? r.continue() : r.fulfill({ json: { ok: true } });
	});
	return p;
}

export const planet = (index: number, more: Json = {}): Json => ({ index, type: 'terran', capacity: 60, bonus: 0, mineral_rich: false, settle_as: 'terran', colony: null, ...more });
export const colony = (star: string, n: number, more: Json = {}): Json => ({ star, planet: n, type: 'terran', capacity: 60, population: 20, factories: 0, missile_bases: 0,
	adv_missile_bases: 0, shield: false, status: 'own', other: null, plague: null, founded_turn: 2, next_production: 6, due_now: false, mineral_rich: false, ...more });
export const other = (id: string, name: string, more: Json = {}): Json => ({ id, status: 'active', entry_known: true, side_name: name, real_name: name, color: '#ff8800', real_color: '#ff8800',
	race: 'alp', human: false, met: true, me: false, ai: false, advantage: null, met_turn: 3, met_star: 'Regulus', labelled: false, ...more });
/** Two of my fleets at Sabik, a few planets there, two empires I know and one I have not met. */
export function busy(v: Json): void {
	v.turn = 5;
	v.players = [v.players[0], other('p7', 'Alp'), other('p8', 'Clu', { race: null, human: true, ai: true, status: 'kicked', labelled: true, advantage: 'fast', met_star: null }),
		other('p9', '?', { met: false, race: null })];
	const f = (id: string, name: string, ships: Json, more: Json = {}): Json => ({ ...v.fleets[0], id, name, ships, pos: v.at, at: 'Sabik', mine: true, destination: null, route: [], stops: [], ...more });
	v.fleets = [f('a', 'Settlers', { transport: 4 }), f('b', 'Guard', { corvette: 2, cruiser: 1 }),
		f('x', '', { scout: 2 }, { owner: 'p7', mine: false }), f('y', '', { corvette: 1 }, { owner: 'neutral', mine: false, at: null, pos: [1, 1] })];
	v.systems = [{ name: 'Sabik', planets: [planet(0, { colony: { owner: 'p1', population: 20, shield: true, factories: 3 } }),
		planet(1, { type: 'barren', settle_as: null, colony: { owner: 'p7', population: null } }), planet(2, { type: 'sub_terran', mineral_rich: true }), planet(3, { type: 'barren' }),
		planet(4, { colony: { owner: 'p1', population: 9 } })] },
	{ name: 'Barnard', planets: [] }, { name: 'Regulus', planets: [planet(0)] }];
	v.colonies = [colony('Sabik', 0, { factories: 3, shield: true, due_now: true, mineral_rich: true }), colony('Sabik', 4, { status: 'held', other: 'p7', population: 9, factories: 2 }),
		colony('Regulus', 0, { status: 'conquered', other: 'p7', plague: { level: 2, left: 3 } })];
}

type Answer = Json | null | ((body: Json, real: () => Promise<Json>) => Json | null | Promise<Json | null>);
/** Made-up answers for whole API paths ("/api/options"); a function may change the real one. null: the server cannot be
 * reached. The object can be changed later. Returns the calls made to those paths. */
export async function answer(page: Page, answers: Record<string, Answer>): Promise<{ path: string; body: Json }[]> {
	const asked: { path: string; body: Json }[] = [];
	await page.route('**/api/**', async (r) => {
		const path = new URL(r.request().url()).pathname;
		if (!(path in answers)) return r.fallback();
		const body = r.request().postDataJSON() ?? {}, a = answers[path];
		asked.push({ path, body });
		try {
			const json = typeof a === 'function' ? await a(body, async () => (await r.fetch()).json()) : a;
			return await (json === null ? r.abort() : r.fulfill({ json }));
		} catch (e) {            // the page has moved on, or the test is over: nobody waits for this answer any more
			if (!/has been (disposed|closed)/.test(String(e))) throw e;
		}
	});
	return asked;
}

/** The site as it is on AWS, for a made-up account (`user: null`: signed out), with Cognito's servers made up too. */
export async function onAws(page: Page, user: Json | null, more: Json = {}, idp: Record<string, Json> = {}) {
	const me: Json = { user: user && { name: 'ann', display: 'Ann', email: 'ann@example.invalid', roles: ['join', 'creator'], via: 'cognito', guest: false, has_password: true, ...user }, dev: false, session_minutes: 60,
		cloud: { mode: 'aws', cognito: { region: 'us-east-1', pool_id: 'p', client_id: 'cid', domain: 'login.example' } },
		plan: { free: true, subscribed: false, subscribed_until: null, next_free_game: null, free_ai_seats: 3, big_players: 6, big_stars: 200 }, terms_needed: null, ...more };
	const cors = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*' }, actions: string[] = [], went: string[] = [];
	await page.route('https://login.example/**', (r) => {
		const url = r.request().url();
		if (url.includes('/oauth2/token')) return r.fulfill({ headers: cors, json: idp.token ?? { error: 'invalid_grant' }, status: idp.token ? 200 : 400 });
		went.push(url);
		return r.fulfill({ headers: cors, status: 204 });                                    // "no content": the browser stays on our page
	});
	await page.route('https://cognito-idp.us-east-1.amazonaws.com/', (r) => {
		const action = (r.request().headers()['x-amz-target'] || '').split('.').pop()!, a = idp[action] ?? {};
		actions.push(action);
		return r.fulfill({ headers: cors, status: a.__type ? 400 : 200, json: a });
	});
	const answers: Record<string, Answer> = { '/api/me': () => me, '/api/dev/users': { users: [] }, '/api/me/record': {}, '/api/me/templates': {}, '/api/notices': {}, '/api/here': { waiting: [], started: [] } };
	const asked = await answer(page, answers);
	return { me, answers, asked, actions, idp, went };
}
