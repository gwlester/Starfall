// This turn's orders (R40-4): every change saves itself to the server, so the only button left is "End turn".
// While the server cannot be reached the orders wait on this device and are sent when it can.
import { ApiError, type Json } from '../api.ts';
import { pref } from '../session.ts';
import type { Game } from './game.svelte.ts';
import type { Pt } from './geo.ts';
import type { Jump } from './passages.ts';
import { countOf, type Lay, type Line, type Load, type LoadOrder } from './buoys.ts';

export type Dest = string | Pt | null;
export interface Debark { count: number; planet: number | null; want: string | null }
/** Two landings of one fleet at the same place are one landing. */
export const samePlace = (a: Omit<Debark, 'count'>, b: Omit<Debark, 'count'>) => a.planet === b.planet && a.want === b.want;
const routeCall = (fid: string, dest: string | Pt) => `route?fleet=${encodeURIComponent(fid)}&to=${encodeURIComponent(String(dest))}`;
const jumpCall = (fid: string, j: Jump) => `route?fleet=${encodeURIComponent(fid)}&way=${encodeURIComponent(j.way)}&to=${encodeURIComponent(String(j.to))}${j.start ? '&start=' + encodeURIComponent(j.start) : ''}`;
const lineCall = (fid: string, l: Line, count: number) => `route?fleet=${encodeURIComponent(fid)}&start=${encodeURIComponent(String(l.start))}&to=${encodeURIComponent(String(l.to))}&every=${l.every}&count=${count}`;
export type Status = 'saved' | 'saving' | 'waiting' | 'offline' | 'error';

const PASS = ['split', 'merge', 'dissolve', 'skip_explore']; // orders this screen does not edit but keeps

export class Orders {
	moves = $state<Record<string, Dest>>({});
	/** A fleet's landings: one for each planet (or "best" choice) it settles this turn. */
	debarks = $state<Record<string, Debark[]>>({});
	ravage = $state<Record<string, number>>({});
	wreck = $state<Record<string, number>>({});
	cut = $state<Record<string, number>>({});
	/** Illusions of mine that shall end: a fleet's id, or star#planet. */
	dispel = $state<Record<string, boolean>>({});
	/** Fleets with a habitat ship that is to become a habitat where they are after this turn's move. */
	unfold = $state<Record<string, boolean>>({});
	/** Sensor buoys a fleet leaves behind: so many after so many percent of the way it flies this turn. */
	lays = $state<Record<string, Lay[]>>({});
	/** Lines of sensor buoys, begun this turn. */
	lines = $state<Record<string, Line>>({});
	loads = $state<Record<string, LoadOrder>>({});
	/** Winning over the people of a colony I hold: begin (true) or stop (false). */
	assim = $state<Record<string, boolean>>({});
	/** Plagues to release: "star#planet" -> which one. */
	release = $state<Record<string, string>>({});
	/** Players whose traders I let in, or keep out, from the next turn on. */
	markets: Record<string, boolean> = $state({});
	/** Trade routes given this turn: a fleet of traders -> the two stars. */
	trades = $state<Record<string, string[]>>({});
	/** Through a wormhole or a gate: a fleet -> which one, and where it comes out. */
	jumps = $state<Record<string, Jump>>({});
	capital = $state<Json[]>([]);
	standing = $state<Json | null>(null);
	fstand = $state<Record<string, Json>>({});
	other: Json[] = [];
	/** The routes of this turn's moves: the server's view has a fleet's route only once the turn is played. */
	previews = $state<Record<string, { route: Pt[]; stops: Pt[]; spots?: Pt[]; goal?: string | null }>>({});
	/** Fleets the player wants to stay where they are until sent somewhere, and that place. Kept on this device: a fleet without a
	 *  move stays anyway, so this only tells which fleets still wait for the player. */
	stay = $state<Record<string, string>>({});
	status = $state<Status>('saved');
	errors = $state<string[]>([]);
	turn = -1;
	ver = 0;                      // bumped on every change (the tutorial uses it too)
	private timer: ReturnType<typeof setTimeout> | null = null;
	private retry: ReturnType<typeof setInterval> | null = null;

	constructor(private g: Game, private delay = 400) {}

	private get key(): string {
		return `orders:${this.g.id}:${this.turn}`;
	}

	/** After the view loads: a new turn starts from what the server holds, or from orders still waiting on this device. */
	sync(v: Json): void {
		if (v.turn === this.turn) return;
		if (this.turn < 0) this.stay = JSON.parse(pref(`stay:${this.g.id}`) || '{}');
		if (this.turn >= 0) pref(`orders:${this.g.id}:${this.turn}`, null);
		this.turn = v.turn;
		this.previews = {};
		const queued = pref(this.key);
		if (queued) {
			try {
				this.fromList(JSON.parse(queued));
				this.status = 'waiting';
				this.schedule(0);
				void this.findRoutes();
				return;
			} catch {
				pref(this.key, null);
			}
		}
		this.fromList(v.pending || []);
		this.status = 'saved';
		this.errors = [];
		void this.findRoutes();
	}

	/** Ask for the routes of moves that were given before this page was opened, or (`anew`) of all: other ships, another speed. */
	async findRoutes(anew = false): Promise<void> {
		const turn = this.turn;
		if (anew) this.previews = {};
		await Promise.all(Object.entries(this.jumps).map(async ([fid, j]) => {
			if (this.previews[fid]) return;
			const r = await this.g.call(jumpCall(fid, j)).catch(() => ({}) as Json);
			if (r.route && this.turn === turn && this.jumps[fid] === j && !this.previews[fid]) this.previews[fid] = { route: r.route, stops: r.stops };
		}));
		await Promise.all(Object.entries(this.lines).map(async ([fid, l]) => {
			if (this.previews[fid]) return;
			const r = await this.g.call(lineCall(fid, l, this.countFor(fid, l))).catch(() => ({}) as Json);
			if (r.route && this.turn === turn && this.lines[fid] === l && !this.previews[fid]) this.previews[fid] = { route: r.route, stops: r.stops, spots: r.spots, goal: r.goal };
		}));
		await Promise.all(Object.entries(this.moves).map(async ([fid, dest]) => {
			if (dest === null || this.previews[fid]) return;
			const r = await this.g.call(routeCall(fid, dest)).catch(() => ({}) as Json);     // only a picture: the order stands without it
			if (r.route && this.turn === turn && String(this.moves[fid]) === String(dest) && !this.previews[fid]) this.previews[fid] = { route: r.route, stops: r.stops };
		}));
	}

	fromList(list: Json[]): void {
		this.moves = {};
		this.debarks = {};
		this.ravage = {};
		this.wreck = {};
		this.cut = {};
		this.assim = {};
		this.dispel = {};
		this.unfold = {};
		this.lays = {};
		this.lines = {};
		this.loads = {};
		this.release = {};
		this.trades = {};
		this.markets = {};
		this.jumps = {};
		this.capital = [];
		this.standing = null;
		this.fstand = {};
		this.other = [];
		for (const o of list) {
			if (o.type === 'move') this.moves[o.fleet_id] = o.destination ?? null;
			else if (o.type === 'debark') this.debarks[o.fleet_id] = [...(this.debarks[o.fleet_id] ?? []), { count: o.count, planet: o.planet ?? null, want: o.want ?? null }];
			else if (o.type === 'ravage') this.ravage[o.star + '#' + o.planet] = o.count;
			else if (o.type === 'destroy_factories') this.wreck[o.star + '#' + o.planet] = o.count;
			else if (o.type === 'cut_swarm') this.cut[o.star + '#' + o.planet] = o.count;
			else if (o.type === 'assimilate') this.assim[o.star + '#' + o.planet] = !o.stop;
			else if (o.type === 'unfold') this.unfold[o.fleet_id] = true;
			else if (o.type === 'lay_buoy') this.lays[o.fleet_id] = [...(this.lays[o.fleet_id] ?? []), { share: o.share ?? 100, count: o.count ?? 1, kind: o.kind ?? null }];
			else if (o.type === 'buoy_line') this.lines[o.fleet_id] = { start: o.start, to: o.to, every: o.every, kind: o.kind ?? null };
			else if (o.type === 'load_buoys') this.loads[o.fleet_id] = o.auto ? { auto: true } : { aboard: { ...o.aboard } };
			else if (o.type === 'dispel') this.dispel[o.fleet_id ?? o.star + '#' + o.planet] = true;
			else if (o.type === 'release') this.release[o.star + '#' + o.planet] = o.plague;
			else if (o.type === 'trade') this.trades[o.fleet_id] = o.stops;
			else if (o.type === 'market') this.markets[o.player] = o.open;
			else if (o.type === 'jump') this.jumps[o.fleet_id] = { way: o.way, start: o.start ?? null, to: o.to };
			else if (o.type === 'load_capital' || o.type === 'land_capital') this.capital.push(o);
			else if (o.type === 'standing') {
				const x: Json = {};
				for (const k of ['targeting', 'offense', 'defense', 'withdraw', 'colony_attack', 'destroy_factories', 'visitors', 'quarantine', 'prizes', 'flee', 'cloak', 'signals', 'course', 'origin']) if (o[k] != null) x[k] = o[k];
				if (o.fleet_id) this.fstand[o.fleet_id] = x;
				else this.standing = x;
			} else if (PASS.includes(o.type)) this.other.push(o);
		}
	}

	list(): Json[] {
		const out: Json[] = [...this.other];
		for (const [fleet_id, destination] of Object.entries(this.moves)) out.push({ type: 'move', fleet_id, destination });
		for (const [fleet_id, all] of Object.entries(this.debarks)) for (const d of all) out.push({ type: 'debark', fleet_id, count: d.count, planet: d.planet, want: d.want });
		for (const [k, count] of Object.entries(this.ravage)) {
			const [star, planet] = k.split('#');
			out.push({ type: 'ravage', star, planet: +planet, count });
		}
		for (const [k, count] of Object.entries(this.wreck)) {
			const [star, planet] = k.split('#');
			out.push({ type: 'destroy_factories', star, planet: +planet, count });
		}
		for (const [k, count] of Object.entries(this.cut)) {
			const [star, planet] = k.split('#');
			out.push({ type: 'cut_swarm', star, planet: +planet, count });
		}
		for (const [k, on] of Object.entries(this.assim)) {
			const [star, planet] = k.split('#');
			out.push({ type: 'assimilate', star, planet: +planet, stop: !on });
		}
		for (const fleet_id of Object.keys(this.unfold)) out.push({ type: 'unfold', fleet_id });
		for (const [fleet_id, all] of Object.entries(this.lays)) for (const l of all) out.push({ type: 'lay_buoy', fleet_id, ...l });
		for (const [fleet_id, l] of Object.entries(this.lines)) out.push({ type: 'buoy_line', fleet_id, ...l });
		for (const [fleet_id, l] of Object.entries(this.loads)) out.push({ type: 'load_buoys', fleet_id, ...l });
		for (const k of Object.keys(this.dispel)) {
			const [star, planet] = k.split('#');
			out.push(planet === undefined ? { type: 'dispel', fleet_id: k } : { type: 'dispel', star, planet: +planet });
		}
		for (const [k, plague] of Object.entries(this.release)) {
			const [star, planet] = k.split('#');
			out.push({ type: 'release', star, planet: +planet, plague });
		}
		for (const [fleet_id, stops] of Object.entries(this.trades)) out.push({ type: 'trade', fleet_id, stops });
		for (const [player, open] of Object.entries(this.markets)) out.push({ type: 'market', player, open });
		for (const [fleet_id, j] of Object.entries(this.jumps)) out.push({ type: 'jump', fleet_id, ...j });
		out.push(...this.capital);
		if (this.standing) out.push({ type: 'standing', ...this.standing });
		for (const [fleet_id, x] of Object.entries(this.fstand)) out.push({ type: 'standing', fleet_id, ...x });
		return out;
	}

	/** Something changed: keep it on this device and save it soon. */
	changed(): void {
		pref(this.key, JSON.stringify(this.list()));
		this.ver++;
		this.status = 'waiting';
		this.schedule(this.delay);
	}
	private schedule(ms: number): void {
		if (this.timer) clearTimeout(this.timer);
		this.timer = setTimeout(() => this.save(), ms);
	}
	/** Send now (also before ending the turn). */
	async flush(): Promise<boolean> {
		if (this.timer) {
			clearTimeout(this.timer);
			this.timer = null;
		}
		if (this.status === 'saved') return true;
		return this.save();
	}
	async save(): Promise<boolean> {
		this.timer = null;
		const list = this.list(), ver = this.ver;
		this.status = 'saving';
		let r: Json;
		try {
			r = await this.g.call('orders', { orders: list });
		} catch (e) {
			if (!(e instanceof ApiError)) throw e;
			this.status = 'offline';
			this.retry ??= setInterval(() => this.save(), 10000);
			return false;
		}
		if (this.retry) clearInterval(this.retry);
		this.retry = null;
		if (ver !== this.ver) return false; // changed again meanwhile: that save is on its way
		if (r.ok) {
			pref(this.key, null);
			this.status = 'saved';
			this.errors = [];
			await this.g.refreshView();
			return true;
		}
		this.status = 'error';
		this.errors = (r.errors || [r.error]).map((e: Json) => (Array.isArray(e) ? e[1] : String(e)));
		return false;
	}
	stop(): void {
		if (this.timer) clearTimeout(this.timer);
		if (this.retry) clearInterval(this.retry);
	}

	// ---- changes ----
	stays(f: Json): boolean {
		return this.stay[f.id] === (f.at ?? '');
	}
	setStay(f: Json, on: boolean): void {
		if (on) this.stay[f.id] = f.at ?? '';
		else delete this.stay[f.id];
		pref(`stay:${this.g.id}`, Object.keys(this.stay).length ? JSON.stringify(this.stay) : null);
	}
	async moveTo(fid: string, dest: Dest): Promise<string | null> {
		if (dest === null) {
			delete this.trades[fid];
			delete this.jumps[fid];
			delete this.lines[fid];
			this.moves[fid] = null;
			delete this.previews[fid];
			this.changed();
			return null;
		}
		const r = await this.g.call(routeCall(fid, dest));
		if (r.error) return r.error;
		this.moves[fid] = dest;
		this.setStay({ id: fid }, false);
		delete this.debarks[fid];
		delete this.trades[fid];
		delete this.jumps[fid];
		delete this.lines[fid];
		this.previews[fid] = { route: r.route, stops: r.stops };
		this.changed();
		return null;
	}
	/** Send a fleet through a wormhole or a gate. Returns what is wrong, or null. */
	async jump(fid: string, j: Jump): Promise<string | null> {
		const r = await this.g.call(jumpCall(fid, j));
		if (r.error) return r.error;
		this.setStay({ id: fid }, false);
		for (const m of [this.moves, this.debarks, this.trades, this.lines] as Record<string, unknown>[]) delete m[fid];
		this.jumps[fid] = j;
		this.previews[fid] = { route: r.route, stops: r.stops };
		this.changed();
		return null;
	}
	cancelMove(fid: string): void {
		delete this.jumps[fid];
		delete this.lines[fid];
		delete this.moves[fid];
		delete this.previews[fid];
		this.changed();
	}
	/** Give a fleet of traders a route (null: take back what was given this turn). */
	setTrade(fid: string, stops: string[] | null): void {
		delete this.moves[fid];
		delete this.previews[fid];
		if (stops) this.trades[fid] = stops;
		else delete this.trades[fid];
		this.changed();
	}
	/** May this player's traders use my markets from the next turn on? `now`: may they already? */
	setMarket(player: string, open: boolean, now: boolean): void {
		if (open === now) delete this.markets[player];
		else this.markets[player] = open;
		this.changed();
	}
	/** Plan a landing, or change the one already planned for that place; a count of 0 takes it back. */
	setDebark(fid: string, d: Debark): void {
		const all = this.debarks[fid] ?? [], at = all.findIndex((x) => samePlace(x, d));
		const next = at < 0 ? [...all, d] : all.map((x, i) => (i === at ? d : x));
		this.debarks[fid] = next.filter((x) => x.count > 0);
		if (!this.debarks[fid].length) delete this.debarks[fid];
		this.changed();
	}
	setCount(kind: 'ravage' | 'wreck' | 'cut', key: string, n: number): void {
		if (n > 0) this[kind][key] = n;
		else delete this[kind][key];
		this.changed();
	}
	/** Release a plague there this turn (null: do not). One plague can only be released once. */
	setDispel(key: string, on: boolean): void {
		if (on) this.dispel[key] = true;
		else delete this.dispel[key];
		this.changed();
	}
	setUnfold(fid: string, on: boolean): void {
		if (on) this.unfold[fid] = true;
		else delete this.unfold[fid];
		this.changed();
	}
	/** Fly to one place and lay a line of buoys from there to another. Returns what is wrong, or null. */
	async setLine(fid: string, l: Line): Promise<string | null> {
		const r = await this.g.call(lineCall(fid, l, this.countFor(fid, l)));
		if (r.error) return r.error;
		this.setStay({ id: fid }, false);
		for (const m of [this.moves, this.debarks, this.trades, this.jumps, this.lays] as Record<string, unknown>[]) delete m[fid];
		this.lines[fid] = l;
		this.previews[fid] = { route: r.route, stops: r.stops, spots: r.spots, goal: r.goal };
		this.changed();
		return null;
	}
	private countFor(fid: string, l: Line): number {
		const given = this.loads[fid], f = this.g.mine.find((x: Json) => x.id === fid), have: Load = (given && 'aboard' in given ? given.aboard : f?.aboard) ?? {};
		return l.kind ? (have[l.kind] ?? 0) : countOf(have);
	}
	setLoad(fid: string, l: LoadOrder | null): void {
		if (l) this.loads[fid] = l;
		else delete this.loads[fid];
		this.changed();
		if (this.lines[fid]) void this.setLine(fid, this.lines[fid]);           // (it may be longer or shorter now)
	}
	setLays(fid: string, lays: Lay[]): void {
		if (lays.length) this.lays[fid] = lays;
		else delete this.lays[fid];
		this.changed();
	}
	/** `now`: is it going on already? */
	setAssim(key: string, on: boolean, now: boolean): void {
		if (on === now) delete this.assim[key];
		else this.assim[key] = on;
		this.changed();
	}
	setRelease(key: string, plague: string | null): void {
		for (const k of Object.keys(this.release)) if (this.release[k] === plague) delete this.release[k];
		if (plague) this.release[key] = plague;
		else delete this.release[key];
		this.changed();
	}
	loadCapital(fid: string): void {
		this.capital = [...this.capital.filter((o) => o.type !== 'load_capital'), { type: 'load_capital', fleet_id: fid }];
		this.changed();
	}
	landCapital(fid: string, planet: number): void {
		this.capital = [...this.capital.filter((o) => o.type !== 'land_capital'), { type: 'land_capital', fleet_id: fid, planet }];
		this.changed();
	}
	cancelCapital(fid: string): void {
		this.capital = this.capital.filter((o) => o.fleet_id !== fid);
		this.changed();
	}
	setStanding(x: Json | null, fid?: string): void {
		if (fid) {
			if (x && Object.keys(x).length) this.fstand[fid] = x;
			else delete this.fstand[fid];
		} else this.standing = x;
		this.changed();
	}
	/** Drop orders for fleets that are gone (after a merge or another reorganization). Returns how many. */
	prune(live: Set<string>): number {
		let n = 0;
		for (const m of [this.moves, this.debarks, this.fstand, this.previews, this.trades, this.jumps, this.unfold, this.lays, this.lines, this.loads] as Record<string, unknown>[])
			for (const id of Object.keys(m)) if (!live.has(id)) {
				delete m[id];
				n++;
			}
		const before = this.capital.length;
		this.capital = this.capital.filter((o) => live.has(o.fleet_id));
		n += before - this.capital.length;
		if (n) this.changed();
		return n;
	}
}
