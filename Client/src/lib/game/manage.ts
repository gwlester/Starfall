// Reorganizing the fleets at one place: the player moves ships between columns (one per fleet, plus new ones);
// this works out the split and merge orders that turn the fleets as they are into the columns as they look now.
import type { Json } from '../api.ts';
import { deckOf } from './production.ts';

export type Ships = Record<string, number>;
/** `was`: the name an existing fleet had. */
export interface Column { id: string | null; name: string; was?: string; orig: Ships; ships: Ships }

const total = (s: Ships) => Object.values(s).reduce((a, b) => a + b, 0);

export function reorgOrders(cols: Column[], newId: () => string): Json[] {
	const out: Json[] = [];
	const members: string[][] = cols.map((c) => (c.id && total(c.ships) > 0 && total(c.orig) > 0 ? [c.id] : []));
	// what each column gives away (> 0) or receives (< 0) of each ship type, matched greedily
	const batches: { to: number; ships: Ships }[][] = cols.map(() => []);
	const types = new Set(cols.flatMap((c) => [...Object.keys(c.orig), ...Object.keys(c.ships)]));
	for (const t of types) {
		const have = cols.map((c) => (c.orig[t] || 0) - (c.ships[t] || 0));
		for (let to = 0; to < cols.length; to++)
			for (let from = 0; from < cols.length && have[to] < 0; from++) {
				if (have[from] <= 0) continue;
				const n = Math.min(have[from], -have[to]);
				have[from] -= n;
				have[to] += n;
				let b = batches[from].find((x) => x.to === to);
				if (!b) batches[from].push((b = { to, ships: {} }));
				b.ships[t] = (b.ships[t] || 0) + n;
			}
	}
	const mergeIn: string[][] = cols.map(() => []);
	cols.forEach((c, from) => {
		const emptied = total(c.ships) === 0;
		batches[from].forEach((b, k) => {
			if (emptied && k === batches[from].length - 1 && c.id) {
				// the last batch of an emptied fleet: the whole fleet merges in, no split needed
				mergeIn[b.to].push(c.id);
				members[from] = members[from].filter((x) => x !== c.id);
				return;
			}
			const id = newId();
			out.push({ type: 'split', fleet_id: c.id, ships: b.ships, new_id: id, name: null });
			mergeIn[b.to].push(id);
		});
	});
	const merges: Json[] = [];
	cols.forEach((c, i) => {
		const ids = [...members[i], ...mergeIn[i]], nm = c.name?.trim() || null;
		if (ids.length > 1) merges.push({ type: 'merge', fleet_ids: ids, new_id: newId(), name: nm });
		else if (ids.length === 1 && !c.id) {
			const sp = out.find((o) => o.new_id === ids[0]);
			if (sp) sp.name = nm;
		}
	});
	return [...out, ...merges];
}

export type NewName = { fleet_id: string; name: string };
const tidy = (s: string) => s.replace(/\s+/g, ' ').trim();
/** The renames that go with `orders` (reorgOrders of the same columns; a merge brings its name along). No two fleets of a player may have
 * the same name, so a fleet whose old name another one is to get steps `aside` before the ships move; the names of the fleets that stay
 * follow `after` it. `others`: the names of the player's other fleets. */
export function renames(cols: Column[], orders: Json[], others: string[]): { bad?: string; aside: NewName[]; after: NewName[] } {
	const stay = cols.filter((c) => total(c.ships) > 0), low = (s: string) => tidy(s).toLowerCase(), used = new Set(others.map(low)), wanted = new Set<string>();
	for (const c of stay) {
		const name = tidy(c.name);
		if (!name && !c.id) continue;                                 // a new fleet without a name gets one
		if (!name || name.length > 30) return { bad: 'A fleet name has 1 to 30 characters.', aside: [], after: [] };
		if (used.has(low(name)) || wanted.has(low(name))) return { bad: `You already have a fleet called '${name}'.`, aside: [], after: [] };
		wanted.add(low(name));
	}
	const was = (c: Column) => c.was ?? c.name, merged = new Set(orders.flatMap((o) => (o.type === 'merge' ? o.fleet_ids : [])));
	for (const c of cols) if (c.id) used.add(low(was(c)));
	const free = () => {
		let n = 1;
		while (used.has(`moving ${n}`) || wanted.has(`moving ${n}`)) n++;
		used.add(`moving ${n}`);
		return `Moving ${n}`;
	};
	const aside = cols.filter((c) => c.id && stay.some((x) => x !== c && low(x.name) === low(was(c)))).map((c) => ({ fleet_id: c.id!, name: free() }));
	const after = stay.filter((c) => c.id && !merged.has(c.id) && tidy(c.name) !== was(c)).map((c) => ({ fleet_id: c.id!, name: tidy(c.name) }));
	return { aside, after };
}

/** Move n ships of type t from column `from` to column `to` ('new' adds a column). Returns the new columns. */
export function moveShips(cols: Column[], from: number, t: string, to: number | 'new', n: number): Column[] {
	const next = cols.map((c) => ({ ...c, ships: { ...c.ships } }));
	if (to === 'new') {
		next.push({ id: null, name: '', orig: {}, ships: {} });
		to = next.length - 1;
	}
	if (to === from) return cols;
	const k = Math.min(n, next[from].ships[t] || 0);
	next[from].ships[t] -= k;
	next[to].ships[t] = (next[to].ships[t] || 0) + k;
	return next.filter((c) => c.id || total(c.ships) > 0);
}

/** Names for new fleets that no other fleet has. */
export function idMaker(me: string): () => string {
	let seq = 0;
	return () => `${me}-r${(Date.now() % 1e6).toString(36)}${seq++}${Math.floor(Math.random() * 1e3)}`;
}

const boats = (s: Ships) => s.patrol_boat || 0;
/** How many patrol boats a move of n from one fleet into another could be raised to, to fill the carriers there; 0: nothing to ask. */
export function fillUp(cols: Column[], from: number, t: string, to: number | 'new', n: number): number {
	if (t !== 'patrol_boat' || to === 'new' || to === from) return 0;
	const have = boats(cols[from].ships), best = Math.min(deckOf(cols[to].ships) - boats(cols[to].ships), have);
	return best > Math.min(n, have) ? best : 0;
}
/** Boats of a fleet that no carrier of its own takes along. */
const loose = (f: Json) => Math.max(0, boats(f.ships) - deckOf(f.ships));
const free = (f: Json) => !f.phantom && !f.prize && !f.trade;
/** A fleet with room on its carriers, at a star where patrol boats of mine are that have no carrier: how much room, and how many boats. */
export function roomFor(f: Json | undefined, mine: Json[]): { room: number; spare: number; aboard: number } | null {
	if (!f?.at || !free(f)) return null;
	const room = deckOf(f.ships) - boats(f.ships), spare = mine.reduce((n, x) => n + (x.id !== f.id && x.at === f.at && free(x) ? loose(x) : 0), 0);
	return room > 0 && spare > 0 ? { room, spare, aboard: boats(f.ships) } : null;
}
/** The orders that put as many of those boats aboard as there is room for. */
export function loadOrders(f: Json, mine: Json[], newId: () => string): Json[] {
	const from = mine.filter((x) => x.id !== f.id && x.at === f.at && free(x) && loose(x) > 0);
	let cols: Column[] = [f, ...from].map((x) => ({ id: x.id, name: x.name, orig: { ...x.ships }, ships: { ...x.ships } })), room = roomFor(f, mine)?.room ?? 0;
	from.forEach((x, i) => {
		const n = Math.min(room, loose(x));
		if (n) cols = moveShips(cols, i + 1, 'patrol_boat', 0, n);
		room -= n;
	});
	return reorgOrders(cols, newId);
}
