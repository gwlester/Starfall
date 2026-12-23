// Filtering and sorting the games lists on the Games page (your games, open games, other games).
import type { Json } from './api';

export type Pace = 'any' | 'realtime' | 'days' | 'none';
export type Sort = 'newest' | 'oldest' | 'name' | 'creator' | 'started' | 'last_turn';

/** The sort orders, and the lists they make sense for (games not started have no start or turn times). */
export const SORTS: { id: Sort; label: string; started?: boolean }[] = [
	{ id: 'newest', label: 'newest first' },
	{ id: 'oldest', label: 'oldest first' },
	{ id: 'name', label: 'name (A to Z)' },
	{ id: 'creator', label: 'creator (A to Z)' },
	{ id: 'started', label: 'started (latest first)', started: true },
	{ id: 'last_turn', label: 'last turn played (latest first)', started: true }
];

export type GameFilter = {
	text: string;          // part of the game's name
	pace: Pace;            // real-time (minutes), multi-day, or no time limit
	creator: string;       // '' for anyone
	seats: number;         // exact number of seats, 0 for any
	openSeats: number;     // at least this many open seats, 0 for any
	map: string;           // map name, '' for any
	status: string;        // '' | 'running' | 'finished' (other games)
	waiting: boolean;      // only games waiting for my move (your games)
	sort: Sort;
};

export const NO_FILTER: GameFilter = { text: '', pace: 'any', creator: '', seats: 0, openSeats: 0, map: '', status: '', waiting: false, sort: 'newest' };

/** A game's pace, from its settings. */
export function paceOf(g: Json): Exclude<Pace, 'any'> {
	const st = g.settings || g;
	if (st.deadline_minutes) return 'realtime';
	if (st.deadline_days) return 'days';
	return 'none';
}

/** Seats nobody has taken yet that anyone may take (invitation seats are kept for one user). */
export const openSeatsOf = (g: Json): number => (g.seats || []).filter((s: Json) => s.kind === 'open' && !s.user).length;

export const mapNameOf = (g: Json): string => g.map?.name || 'Original map';

/** Whether any filter is set (the sort alone does not count). */
export const filtering = (f: GameFilter): boolean =>
	!!(f.text.trim() || f.pace !== 'any' || f.creator || f.seats || f.openSeats || f.map || f.status || f.waiting);

export function applyFilter(list: Json[], f: GameFilter): Json[] {
	const text = f.text.trim().toLowerCase();
	const out = list.filter((g) =>
		(!text || String(g.name).toLowerCase().includes(text)) &&
		(f.pace === 'any' || paceOf(g) === f.pace) &&
		(!f.creator || g.creator === f.creator) &&
		(!f.seats || (g.seats || []).length === f.seats) &&
		(!f.openSeats || openSeatsOf(g) >= f.openSeats) &&
		(!f.map || mapNameOf(g) === f.map) &&
		(!f.status || g.status === f.status) &&
		(!f.waiting || !!g.my_move));
	const text_ = (k: string) => (a: Json, b: Json) => String(a[k] ?? '').localeCompare(String(b[k] ?? ''), undefined, { sensitivity: 'base' });
	const latest = (k: string) => (a: Json, b: Json) => (b[k] || 0) - (a[k] || 0);   // games without the time go last
	const by: Record<Sort, (a: Json, b: Json) => number> = {
		newest: latest('created'),
		oldest: (a, b) => (a.created || 0) - (b.created || 0),
		name: text_('name'),
		creator: text_('creator'),
		started: latest('started'),
		last_turn: latest('last_turn_at')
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
		paces: uniq(list.map(paceOf))
	};
}
