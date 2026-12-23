// Filtering and sorting the games lists on the Games page (your games, open games, other games).
import type { Json } from './api';

export type Pace = 'any' | 'realtime' | 'days' | 'none';
export type Sort = 'newest' | 'oldest' | 'name' | 'creator' | 'started' | 'last_turn' | 'time_left';
export type MapKind = 'original' | 'real' | 'generated' | 'creator';
export type Length = 'short' | 'medium' | 'long' | 'unlimited';
export type Maker = 'quick' | 'solo' | 'player';

/** The sort orders, and the lists they make sense for (games not started have no start, turn or time left). */
export const SORTS: { id: Sort; label: string; started?: boolean }[] = [
	{ id: 'newest', label: 'newest first' },
	{ id: 'oldest', label: 'oldest first' },
	{ id: 'name', label: 'name (A to Z)' },
	{ id: 'creator', label: 'creator (A to Z)' },
	{ id: 'started', label: 'started (latest first)', started: true },
	{ id: 'last_turn', label: 'last turn played (latest first)', started: true },
	{ id: 'time_left', label: 'time left in the turn (least first)', started: true }
];

export const MAP_KINDS: Record<MapKind, string> = { original: 'the original map', real: 'real stars', generated: 'generated for the game', creator: "a player's map" };
export const LENGTHS: Record<Length, string> = { short: 'up to 20 turns', medium: '21 to 35 turns', long: '36 turns or more', unlimited: 'no turn limit' };
export const MAKERS: Record<Maker, string> = { quick: 'quick games (by Starfall)', solo: 'solo against AIs', player: 'made by a player' };

export type GameFilter = {
	text: string;          // part of the game's name
	pace: Pace;            // real-time (minutes), multi-day, or no time limit
	creator: string;       // '' for anyone
	seats: number;         // exact number of seats, 0 for any
	openSeats: number;     // at least this many open seats, 0 for any
	map: string;           // map name, '' for any
	mapKind: MapKind | '';
	status: string;        // '' | 'lobby' | 'running' | 'finished'
	waiting: boolean;      // only games waiting for my move (your games)
	scenario: string;      // '' | 'standard' | 'space_gamer_2'
	ai: '' | 'with' | 'without';
	maker: Maker | '';
	visibility: '' | 'public' | 'invite';
	length: Length | '';
	ctf: '' | 'on' | 'off';
	disasters: '' | 'on' | 'off';
	sort: Sort;
};

export const NO_FILTER: GameFilter = {
	text: '', pace: 'any', creator: '', seats: 0, openSeats: 0, map: '', mapKind: '', status: '', waiting: false,
	scenario: '', ai: '', maker: '', visibility: '', length: '', ctf: '', disasters: '', sort: 'newest'
};

const settingsOf = (g: Json): Json => g.settings || g;

/** A game's pace, from its settings. */
export function paceOf(g: Json): Exclude<Pace, 'any'> {
	const st = settingsOf(g);
	if (st.deadline_minutes) return 'realtime';
	if (st.deadline_days) return 'days';
	return 'none';
}

/** Seats nobody has taken yet that anyone may take (invitation seats are kept for one user). */
export const openSeatsOf = (g: Json): number => (g.seats || []).filter((s: Json) => s.kind === 'open' && !s.user).length;

export const mapNameOf = (g: Json): string => g.map?.name || 'Original map';

export function mapKindOf(g: Json): MapKind {
	const id = String(g.map?.id || settingsOf(g).map_id || 'original');
	if (id === 'original') return 'original';
	if (id.startsWith('real-')) return 'real';
	if (id.startsWith('random-')) return 'generated';
	return 'creator';
}

export function lengthOf(g: Json): Length {
	const t = settingsOf(g).turns;
	if (!t) return 'unlimited';
	return t <= 20 ? 'short' : t <= 35 ? 'medium' : 'long';
}

export const makerOf = (g: Json): Maker => (g.solo ? 'solo' : g.quick ? 'quick' : 'player');
const hasAi = (g: Json): boolean => (g.seats || []).some((s: Json) => s.kind === 'ai');
const onOff = (want: string, is: boolean): boolean => !want || (want === 'on') === is;

/** How many filters are set (the sort does not count): shown on the Filter… button. */
export function activeCount(f: GameFilter): number {
	return [f.text.trim(), f.pace !== 'any', f.creator, f.seats, f.openSeats, f.map, f.mapKind, f.status, f.waiting,
		f.scenario, f.ai, f.maker, f.visibility, f.length, f.ctf, f.disasters].filter(Boolean).length;
}

/** Whether any filter is set (the sort alone does not count). */
export const filtering = (f: GameFilter): boolean => activeCount(f) > 0;

export function applyFilter(list: Json[], f: GameFilter): Json[] {
	const text = f.text.trim().toLowerCase();
	const out = list.filter((g) =>
		(!text || String(g.name).toLowerCase().includes(text)) &&
		(f.pace === 'any' || paceOf(g) === f.pace) &&
		(!f.creator || g.creator === f.creator) &&
		(!f.seats || (g.seats || []).length === f.seats) &&
		(!f.openSeats || openSeatsOf(g) >= f.openSeats) &&
		(!f.map || mapNameOf(g) === f.map) &&
		(!f.mapKind || mapKindOf(g) === f.mapKind) &&
		(!f.status || g.status === f.status) &&
		(!f.waiting || !!g.my_move) &&
		(!f.scenario || (settingsOf(g).scenario || 'standard') === f.scenario) &&
		(!f.ai || (f.ai === 'with') === hasAi(g)) &&
		(!f.maker || makerOf(g) === f.maker || (f.maker === 'quick' && !!g.quick)) &&   // quick includes solo
		(!f.visibility || (g.visibility || 'public') === f.visibility) &&
		(!f.length || lengthOf(g) === f.length) &&
		onOff(f.ctf, !!settingsOf(g).capture_the_flag) &&
		onOff(f.disasters, (settingsOf(g).disasters || 'off') !== 'off'));
	const text_ = (k: string) => (a: Json, b: Json) => String(a[k] ?? '').localeCompare(String(b[k] ?? ''), undefined, { sensitivity: 'base' });
	const latest = (k: string) => (a: Json, b: Json) => (b[k] || 0) - (a[k] || 0);   // games without the time go last
	const by: Record<Sort, (a: Json, b: Json) => number> = {
		newest: latest('created'),
		oldest: (a, b) => (a.created || 0) - (b.created || 0),
		name: text_('name'),
		creator: text_('creator'),
		started: latest('started'),
		last_turn: latest('last_turn_at'),
		time_left: (a, b) => (a.deadline || Infinity) - (b.deadline || Infinity) || 0    // no time limit: last
	};
	return out.sort((a, b) => by[f.sort](a, b) || latest('created')(a, b));
}

/** The choices each filter offers: only values some game in the list has. */
export function choices(list: Json[]) {
	const uniq = <T,>(xs: T[]) => [...new Set(xs)].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
	return {
		creators: uniq(list.map((g) => String(g.creator))),
		seats: uniq(list.map((g) => (g.seats || []).length)),
		maxOpen: Math.max(0, ...list.map(openSeatsOf)),
		maps: uniq(list.map(mapNameOf)),
		mapKinds: (Object.keys(MAP_KINDS) as MapKind[]).filter((k) => list.some((g) => mapKindOf(g) === k)),
		lengths: (Object.keys(LENGTHS) as Length[]).filter((l) => list.some((g) => lengthOf(g) === l)),
		makers: (Object.keys(MAKERS) as Maker[]).filter((m) => list.some((g) => makerOf(g) === m || (m === 'quick' && g.quick))),
		paces: uniq(list.map(paceOf))
	};
}
