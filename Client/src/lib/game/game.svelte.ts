// One game as this player sees it: the map, the view (fog of war applied by the server), the turn reports,
// and what is selected on screen. Pages and panels share one Game.
import { api, engine, type Json } from '../api.ts';
import { app } from '../app.svelte.ts';
import { SvelteMap } from 'svelte/reactivity';
import { AS_IT_IS, Geo, type Flip, type Pt } from './geo.ts';
import { Words, stationed, type Losses, type ReportItem } from './text.ts';
import { idMaker, loadOrders, roomFor } from './manage.ts';
import { pref } from '../session.ts';
import { Orders } from './orders.svelte.ts';

/** What is asked of the game engine (the plugin's `play_...`); everything else, like chat and resigning, is housekeeping's. */
const PLAY = ['map', 'route', 'orders', 'production', 'reorganize', 'rename', 'opening', 'end_turn'];

/** The engine's report, a list of {turn, events} in the order they happened, as the panels want it: one entry a turn, the latest first. */
export function byTurn(list: Json[]): Json[] {
	const out: Json[] = [];
	for (const t of list) {
		const last = out[out.length - 1];
		if (last?.turn === t.turn) last.events = [...last.events, ...t.events];
		else out.push({ ...t });
	}
	return out.reverse();
}

export const NEUTRAL_COLOR = '#b9b9b9';

export class Game {
	map = $state.raw<Json | null>(null);
	view = $state.raw<Json | null>(null);
	report = $state.raw<Json | null>(null);
	error = $state('');
	/** The selected fleet (one of mine) and the star whose card is open. */
	selected = $state<string | null>(null);
	/** Which of my fleets the Fleets panel lists. */
	fleetFilter = $state<'need' | 'has' | 'all'>('all');
	fitsFilter(f: Json): boolean {
		return this.fleetFilter === 'all' || this.words!.hasOrders(f, this.orders) === (this.fleetFilter === 'has');
	}
	starSel = $state<string | null>(null);
	/** An end of a wormhole in empty space whose card is open. */
	spotSel = $state<[number, number] | null>(null);
	/** A point marked on the map with circles that shrink onto it. */
	ping = $state.raw<Pt | null>(null);
	/** A line of sensor buoys being pointed out: the next clicks on the map say where it starts and ends. */
	lining = $state.raw<{ fid: string; start: string | Pt | null } | null>(null);
	/** The production window is out of the way for a look at the map; its plans are kept. */
	peek = $state(false);
	/** Folding sections the player opened or closed, for as long as the game is on screen. */
	private folds = new SvelteMap<string, boolean>();
	isOpen(id: string, start = false): boolean {
		return this.folds.get(id) ?? start;
	}
	fold(id: string, open: boolean, start = false): void {
		if (open !== this.isOpen(id, start)) this.folds.set(id, open);
	}
	/** The last turn whose report this player dismissed (on this device; -1: none yet). */
	private seen = $state(-1);
	/** The turn the view was at when the reports were last asked for. */
	reported = $state(-1);
	/** Turns that were played: not the one going on. */
	private played = $derived((this.report?.turns ?? []).filter((t: Json) => t.turn < this.view?.turn || this.view?.phase === 'finished') as Json[]);
	/** What happened in turns this player has not seen, the latest first, without the quiet ones. On a new device: the latest turn only. */
	news = $derived.by((): { turn: number; items: ReportItem[]; losses: Losses }[] => {
		if (!this.words || this.view?.game?.tutorial || this.view?.me.left) return [];
		return (this.seen < 0 ? this.played.slice(0, 1) : this.played.filter((t) => t.turn > this.seen))
			.map((t) => ({ turn: t.turn, items: this.words!.reportItems(t.events), losses: this.words!.losses(t.events) })).filter((t) => t.items.length);
	});
	dismissNews(): void {
		this.seen = this.played[0]?.turn ?? this.seen;
		pref(`turnSeen:${this.id}`, String(this.seen));
	}

	/** A carrier with room that was told to leave patrol boats behind: the player is asked about them first. */
	leaving = $state.raw<{ fid: string; name: string; star: string; room: number; spare: number; aboard: number; go: (fid: string) => unknown } | null>(null);
	/** Fleets the player sent off as they were this turn: not asked about again. */
	private asIs = new Set<string>();
	/** Send a fleet off (`go`), after asking about patrol boats that could come along. */
	setOut(fid: string, go: (fid: string) => unknown): void {
		const f = this.mine.find((x: Json) => x.id === fid), b = roomFor(f, this.mine);
		if (b && !this.asIs.has(`${this.view!.turn}:${fid}`)) this.leaving = { ...b, fid, name: f.name, star: f.at, go };
		else void go(fid);
	}
	sendAsIs(): void {
		const a = this.leaving!;
		this.asIs.add(`${this.view!.turn}:${a.fid}`);
		this.leaving = null;
		void a.go(a.fid);
	}
	/** Take the boats aboard, then go. Returns what is wrong, or null. */
	async loadAndSend(): Promise<string | null> {
		const a = this.leaving!, f = this.mine.find((x: Json) => x.id === a.fid), own = { ...f?.standing, ...this.orders.fstand[a.fid] };
		const ords = f ? loadOrders(f, this.mine, idMaker(this.view!.me.id)) : [];
		if (!ords.length) return 'the boats are not there any more';
		const r = await this.regroup(ords);
		if (r.error) return r.error;
		const id = ords.find((o) => o.type === 'merge' && o.fleet_ids.includes(a.fid))!.new_id;
		if (Object.keys(own).length) this.orders.setStanding(own, id);             // (fleets with different ones lose them when they merge)
		this.leaving = null;
		await a.go(id);
		return null;
	}
	/** Split and merge fleets now. The selection follows a fleet into the one it was merged into; planned orders of fleets that are gone are dropped. */
	async regroup(ords: Json[]): Promise<{ error?: string; dropped: number }> {
		const was = this.selected, r = await this.call('reorganize', { orders: ords });
		if (!r.ok) return { error: (r.errors || [[0, r.error]]).map((e: Json) => (Array.isArray(e) ? e[1] : e)).join('; '), dropped: 0 };
		await this.load(true);
		const into = ords.find((o) => o.type === 'merge' && was && o.fleet_ids.includes(was));
		if (into && this.fleets.some((f: Json) => f.id === into.new_id)) this.selected = into.new_id;
		const dropped = this.orders.prune(new Set(this.mine.map((f: Json) => f.id)));
		void this.orders.findRoutes(true);
		return { dropped };
	}
	msg = $state('');
	/** The game's chat (R28): messages, unread count, who I may write to privately. */
	chat = $state.raw<Json | null>(null);
	/** True while the chat is on screen, so reading it marks it read. */
	chatOpen = false;
	msgBad = $state(false);
	/** Which way round this player sees the map (on this device). */
	flip = $state<Flip>(AS_IT_IS);
	geo = $derived(this.map ? new Geo(this.map.bounds, this.flip) : null);
	words = $derived(this.view ? new Words(this.view) : null);
	stars = $derived(new Map<string, Json>((this.map?.stars || []).map((s: Json) => [s.name, s])));
	systems = $derived(new Map<string, Json>((this.view?.systems || []).map((s: Json) => [s.name, s])));
	mine = $derived((this.view?.fleets || []).filter((f: Json) => f.mine));
	/** Those of mine that can go somewhere: the ones listed as fleets. */
	fleets = $derived(this.mine.filter((f: Json) => !stationed(f)));
	/** The fleet whose star's fleets are being rearranged from a star card. */
	managing = $state<string | null>(null);
	private timer: ReturnType<typeof setInterval> | null = null;
	/** Housekeeping's part: the pass for my seat at the engine, and what it knows of the game (name, deadline, lesson ...). */
	private pass = '';
	private info: Json = {};
	orders: Orders;

	constructor(public id: string) {
		this.orders = new Orders(this);
		this.seen = Number(pref(`turnSeen:${id}`) || -1);
	}

	/** A call about this game: "orders" -> the engine, "resign" -> housekeeping. End turn in a lesson is housekeeping's: it checks the step. */
	async call(path: string, body?: unknown, background = false): Promise<Json> {
		const [name, query] = path.split('?');
		if (!PLAY.includes(name) || (name === 'end_turn' && this.info.tutorial)) return api(`/api/g/${encodeURIComponent(this.id)}/${path}`, body, { background });
		return this.ask(`ask/${name}`, body ?? Object.fromEntries(new URLSearchParams(query)));
	}
	/** Ask the engine. A pass lasts an hour, and ends when the seat changes hands: get a new one and try once more. */
	private async ask(path: string, body?: unknown): Promise<Json> {
		const go = () => engine(`/runs/${encodeURIComponent(this.id)}/${path}`, this.pass, body);
		const r = await go();
		if (r.status !== 401 && r.status !== 403) return r;
		const h = await this.housekeeping(true);
		return h.error ? h : go();
	}
	/** What housekeeping knows of the game. It is told which turn we see, in case it has not heard of it yet. */
	private async housekeeping(background: boolean, seen?: Json): Promise<Json> {
		const h = await this.call('game' + (seen ? `?turn=${seen.turn}&phase=${seen.phase}` : ''), undefined, background);
		if (!h.error) {
			this.pass = h.pass;
			this.info = h.game;
		}
		return h;
	}
	/** The engine's view with housekeeping's part in `game`. Housekeeping goes first: it ends a turn whose time is up. */
	private async look(background: boolean): Promise<Json> {
		let h = await this.housekeeping(background);
		if (h.error) return h;
		const v = await this.ask('view');
		if (v.error) return v;
		if (v.turn !== h.game.turn || v.phase !== h.game.phase) h = await this.housekeeping(background, v);
		if (h.error) return h;
		const people = h.game.people;
		if (v.result && people) v.result.table = v.result.table.map((r: Json) => ({ ...r, ...people[r.player] }));
		return { ...v, game: { ...h.game, ready: v.ready, waiting: v.waiting } };
	}
	private async loadReport(): Promise<void> {
		const turn = this.view!.turn;
		try {
			const r = await this.ask('report');
			if (!r.error) this.report = { turns: byTurn(r.events) };
		} finally {
			this.reported = turn;
		}
	}

	async start(): Promise<void> {
		const h = await this.housekeeping(false);
		const m = h.error ? h : await this.call('map');
		if (m.error) {
			this.error = m.error;
			return;
		}
		this.map = m;
		await this.load();
		await this.loadChat(true);
		// keep an eye on the game while waiting for the others, and on the chat
		this.timer = setInterval(() => {
			this.poll();
			if (document.visibilityState === 'visible') this.loadChat(true);
		}, 15000);
	}
	stop(): void {
		if (this.timer) clearInterval(this.timer);
		this.timer = null;
		this.orders.stop();
		app.gameArtId = null;
	}
	async load(background = false): Promise<void> {
		const v = await this.look(background);
		if (v.error) {
			this.error = v.error;
			return;
		}
		this.setView(v);
		await this.loadReport();
	}
	/** The view only (after orders are saved: routes and planned moves come back from the server). The engine knows no sessions: this
	 *  is how housekeeping sees that somebody is playing. */
	async refreshView(): Promise<void> {
		const v = await this.look(false), turn = this.view?.turn;
		if (v.error) return;
		this.setView(v);
		if (v.turn !== turn) await this.loadReport();                            // (the turn was played meanwhile)
	}
	private setView(v: Json): void {
		this.error = '';
		this.view = v;
		app.gameArtId = v.game?.art_set && v.game.art_set !== 'any' ? v.game.art_set : null;
		const art = v.game?.art_set;
		if (art?.startsWith('theme:') && !app.themes[art])                   // a creator's theme: the game's own copy
			this.call('theme', undefined, true).then((r: Json) => r.theme && app.addTheme({ ...r.theme, id: art.slice(6) }));
		this.orders.sync(v);
		if (this.selected && !this.fleets.some((f: Json) => f.id === this.selected)) this.selected = null;
	}
	async poll(): Promise<void> {
		if (!this.view?.game?.ready || document.visibilityState !== 'visible') return;
		const t = this.view.turn;
		await this.load(true);
		if (this.view && this.view.turn !== t) this.say(`Turn resolved. It is now turn ${this.view.turn}.`);
	}
	async loadChat(background = false): Promise<void> {
		try {
			const r = await this.call(`chat?mark=${this.chatOpen ? 1 : ''}`, undefined, background);
			if (!r.messages) return;
			const before = this.chat ? this.chat.unread : -1;
			this.chat = r;
			if (background && before >= 0 && r.unread > before && !this.chatOpen) this.say(`New chat message${r.unread > 1 ? 's' : ''} (${r.unread}).`);
		} catch {
			/* offline: try again next time */
		}
	}
	say(t: string, bad = false): void {
		this.msg = t;
		this.msgBad = bad;
	}

	star(name: string): Json {
		return this.stars.get(name);
	}
	/** A player's color on this screen: the art set may redraw a race's own color (unless I gave them my own). */
	colorOf(pid: string): string {
		if (pid === 'neutral') return app.art.id === 'parchment' ? '#7a6243' : NEUTRAL_COLOR;
		const p = (this.view?.players || []).find((x: Json) => x.id === pid);
		if (!p) return '#888';
		const pal = (app.art as Json).players;
		if (pal && !p.labelled && p.race && p.met && p.color === p.real_color) return pal[p.race] || p.color;
		return p.color;
	}
	selectFleet(id: string | null): void {
		this.selected = id;
	}
	openStar(name: string | null): void {
		this.starSel = name;
		this.spotSel = null;
	}
	openSpot(pos: [number, number] | null): void {
		this.starSel = null;
		this.spotSel = pos;
	}

	/** The turn is being ended, or the next has only just come: a second click of a double-click must not end that one too. */
	ending = $state(false);
	async endTurn(): Promise<void> {
		if (this.ending) return;
		this.ending = true;
		try {
			await this.sendEnd();
		} finally {
			setTimeout(() => (this.ending = false), 700);
		}
	}
	private async sendEnd(): Promise<void> {
		if (!(await this.orders.flush())) return this.say('Your orders are not saved yet, so the turn was not ended. ' + (this.orders.errors.join('; ') || 'The server cannot be reached.'), true);
		const r = await this.call('end_turn', {});
		await this.load();
		this.sayEnd(r);
	}
	async forceTurn(): Promise<void> {
		const r = await this.call('force_turn', {});
		await this.load();
		this.sayEnd(r);
	}
	sayEnd(r: Json): void {
		if (r.ok === false || r.error) return this.say((r.errors || [r.error]).join('; '), true);
		if (!r.resolved) return this.say(`Turn ended. Waiting for ${r.waiting?.length ? r.waiting.map((p: string) => this.words?.sideName(p) ?? p).join(', ') : 'the others'}.`);
		this.say(r.auto_skipped
			? `Turn resolved. ${r.auto_skipped} more turn${r.auto_skipped > 1 ? 's were' : ' was'} skipped automatically because you had nothing you could do. It is now turn ${r.turn}.`
			: `Turn resolved. It is now turn ${r.turn}.`);
	}
}
