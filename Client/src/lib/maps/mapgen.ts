// Random star maps, made in the browser (decisions R42-6, R42-7). The server only checks and stores them.
//
// Stars are scattered at the real density near the Sun (0.14 per cubic parsec) in a flattened region, seen from above,
// then scaled so the average distance from a star to its nearest neighbour is the original board's (2.4 units). Star
// types follow the random star system tables (the server sends the odds). Stars get catalogue names ("SFC 2381").
//
// With `auto` the generator also picks the entry points (evenly along the perimeter), a home star (type G) near each
// entry, the guarded star (the one nearest the middle) and some clouds; `autopick` does the same for a map being edited.

export type Pt = [number, number];
export type MapStar = { name: string; x: number; y: number; type: string };
export type MapDisc = { x: number; y: number; r: number; sides?: number };
export type StarMap = {
	format: number;
	id: string;
	name: string;
	author: string;
	description: string;
	max_players: number;
	stars: MapStar[];
	clouds: MapDisc[];
	entries: { x: number; y: number }[];
	home_stars: string[];
	guarded: string | null;
	[k: string]: unknown;
};
/** [highest roll of 1-100, star type], as the server's random star system table gives them. */
export type StarOdds = [number, string][];

export const DENSITY = 0.14; // stars per cubic parsec
export const MEAN_GAP = 2.4; // map units: the original board's average nearest-neighbour distance
export const FLATTEN = 0.35; // thickness of the region against its width
export const ASPECT = 4 / 3; // wider than tall, like a screen
export const MIN_GAP = 1; // stars at least this far apart (as the server's check)
export const COMMAND_RANGE = 8;
export const MIN_STARS = 10;
export const MAX_STARS = 500;
export const MAX_PLAYERS = 12;
export const DEFAULT_ODDS: StarOdds = [[15, 'B'], [30, 'F'], [55, 'G'], [70, 'K'], [100, 'M']];

// -- a seeded random source --------------------------------------------------------------------------------------

export type Rnd = { random: () => number; uniform: (a: number, b: number) => number; int: (a: number, b: number) => number };

/** A repeatable random source from any seed (xmur3 hash into mulberry32). */
export function rng(seed: string | number = Math.random()): Rnd {
	const s = String(seed);
	let h = 1779033703 ^ s.length;
	for (let i = 0; i < s.length; i++) {
		h = Math.imul(h ^ s.charCodeAt(i), 3432918353);
		h = (h << 13) | (h >>> 19);
	}
	h = Math.imul(h ^ (h >>> 16), 2246822507);
	h = Math.imul(h ^ (h >>> 13), 3266489909);
	let a = (h ^= h >>> 16) >>> 0;
	const random = () => {
		a = (a + 0x6d2b79f5) | 0;
		let t = Math.imul(a ^ (a >>> 15), 1 | a);
		t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
	return { random, uniform: (lo, hi) => lo + (hi - lo) * random(), int: (lo, hi) => lo + Math.floor(random() * (hi - lo + 1)) };
}

const dist = (a: Pt, b: Pt) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const r3 = (v: number) => Math.round(v * 1000) / 1000;
const r2 = (v: number) => Math.round(v * 100) / 100;
const key = (cx: number, cy: number) => `${cx},${cy}`;

function gridOf(pts: Pt[], cell: number) {
	const g = new Map<string, number[]>();
	pts.forEach((p, i) => {
		const k = key(Math.floor(p[0] / cell), Math.floor(p[1] / cell));
		const l = g.get(k);
		if (l) l.push(i);
		else g.set(k, [i]);
	});
	return g;
}

/** The average distance from each point to its nearest neighbour. */
export function meanNN(pts: Pt[]): number {
	const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
	const spread = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), 1e-9);
	const cell = (3 * spread) / Math.sqrt(Math.max(1, pts.length));
	const g = gridOf(pts, cell);
	let total = 0;
	pts.forEach((p, i) => {
		const cx = Math.floor(p[0] / cell), cy = Math.floor(p[1] / cell);
		let best = Infinity;
		for (let ring = 1; ring <= 50 && (best === Infinity || best > (ring - 1) * cell); ring++)
			for (let dx = -ring; dx <= ring; dx++)
				for (let dy = -ring; dy <= ring; dy++)
					for (const j of g.get(key(cx + dx, cy + dy)) || []) if (j !== i) best = Math.min(best, dist(p, pts[j]));
		total += best < Infinity ? best : 0;
	});
	return total / pts.length;
}

/** n star positions in map units, centred on (0, 0), at least MIN_GAP apart. */
export function scatter(rnd: Rnd, n: number): Pt[] {
	const volume = n / DENSITY; // an elliptic slab: width 2a, height 2a / ASPECT, thickness FLATTEN * 2a
	let a = Math.cbrt(volume / ((Math.PI / ASPECT) * 2 * FLATTEN));
	let b = a / ASPECT;
	const one = (): Pt => {
		for (;;) {
			const x = rnd.uniform(-a, a), y = rnd.uniform(-b, b);
			if ((x / a) ** 2 + (y / b) ** 2 <= 1) return [x, y]; // the depth is dropped: seen from above
		}
	};
	let pts = Array.from({ length: n }, one);
	for (let pass = 0; pass < 8; pass++) {
		const k = MEAN_GAP / meanNN(pts);
		pts = pts.map(([x, y]) => [x * k, y * k]);
		a *= k;
		b *= k;
		let moved = false;
		const g = gridOf(pts, 1);
		for (let i = 0; i < n; i++) {
			for (let t = 0; t < 200; t++) {
				const p = pts[i], cx = Math.floor(p[0]), cy = Math.floor(p[1]);
				let clash = false;
				for (let dx = -1; dx <= 1 && !clash; dx++)
					for (let dy = -1; dy <= 1 && !clash; dy++)
						for (const j of g.get(key(cx + dx, cy + dy)) || []) if (j !== i && dist(p, pts[j]) < MIN_GAP + 0.01) clash = true; // a little room for the rounding to 3 places
				if (!clash) break;
				const here = g.get(key(cx, cy))!;
				here.splice(here.indexOf(i), 1);
				pts[i] = one();
				const k2 = key(Math.floor(pts[i][0]), Math.floor(pts[i][1]));
				(g.get(k2) || g.set(k2, []).get(k2)!).push(i);
				moved = true;
			}
		}
		if (!moved && Math.abs(meanNN(pts) - MEAN_GAP) < 0.05) break;
	}
	const mx = pts.reduce((s, p) => s + p[0], 0) / n, my = pts.reduce((s, p) => s + p[1], 0) / n;
	return pts.map(([x, y]) => [r3(x - mx), r3(y - my)]);
}

export function starTypes(rnd: Rnd, n: number, odds: StarOdds = DEFAULT_ODDS): string[] {
	return Array.from({ length: n }, () => {
		const roll = rnd.int(1, 100);
		return (odds.find(([top]) => roll <= top) || odds[odds.length - 1])[1];
	});
}

export function catalogueNames(rnd: Rnd, n: number, prefix = 'SFC'): string[] {
	const span = Math.max(9000, n * 3), seen = new Set<number>(), out: string[] = [];
	while (out.length < n) {
		const k = 1000 + Math.floor(rnd.random() * span);
		if (!seen.has(k)) seen.add(k), out.push(`${prefix} ${k}`);
	}
	return out;
}

/** Convex hull, counter-clockwise (monotone chain). */
export function hull(pts: Pt[]): Pt[] {
	const p = [...new Map(pts.map((q) => [key(q[0], q[1]), q])).values()].sort((u, v) => u[0] - v[0] || u[1] - v[1]);
	if (p.length < 3) return p;
	const cross = (o: Pt, a: Pt, b: Pt) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
	const lower: Pt[] = [], upper: Pt[] = [];
	for (const q of p) {
		while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], q) <= 0) lower.pop();
		lower.push(q);
	}
	for (const q of [...p].reverse()) {
		while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], q) <= 0) upper.pop();
		upper.push(q);
	}
	return lower.slice(0, -1).concat(upper.slice(0, -1));
}

/** n entry points spaced evenly along the perimeter of the map (the outline of the stars), 1 unit outside it. */
export function pickEntries(pts: Pt[], n: number, rnd: Rnd): Pt[] {
	const h = hull(pts);
	const edges = h.map((a, i) => [a, h[(i + 1) % h.length]] as [Pt, Pt]);
	const lengths = edges.map(([a, b]) => dist(a, b));
	const total = lengths.reduce((s, l) => s + l, 0);
	const start = rnd.uniform(0, total / n);
	const out: Pt[] = [];
	for (let k = 0; k < n; k++) {
		let s = (start + (k * total) / n) % total;
		for (let i = 0; i < edges.length; i++) {
			const [a, b] = edges[i], ln = lengths[i];
			if (s <= ln || i === edges.length - 1) {
				const t = ln ? Math.min(1, s / ln) : 0;
				const px = a[0] + (b[0] - a[0]) * t, py = a[1] + (b[1] - a[1]) * t;
				const nx = ln ? (b[1] - a[1]) / ln : 0, ny = ln ? -(b[0] - a[0]) / ln : 0; // outward: the outline runs counter-clockwise
				out.push([r3(px + nx), r3(py + ny)]);
				break;
			}
			s -= ln;
		}
	}
	return out;
}

/** A star 2 to 8 units from each entry (nearest to 4 units), made type G. Changes `stars`. With `realFirst` (real
 *  star maps) a star that is already type G is taken when one is close enough (1 to 10 units), so real stars keep
 *  their types where possible. */
export function pickHomes(stars: MapStar[], entries: Pt[], realFirst = false): string[] {
	const used = new Set<string>(), out: string[] = [];
	for (const e of entries) {
		let best: MapStar | null = null, bestKey = [Infinity, Infinity, Infinity];
		for (const s of stars) {
			if (used.has(s.name)) continue;
			const d = dist(e, [s.x, s.y]);
			const real = realFirst && s.type === 'G' && d >= 1 && d <= 10 ? 0 : 1;
			const k = [realFirst ? real : 0, d >= 2 && d <= 8 ? 0 : 1, Math.abs(d - 4)];
			if (k[0] < bestKey[0] || (k[0] === bestKey[0] && (k[1] < bestKey[1] || (k[1] === bestKey[1] && k[2] < bestKey[2])))) (best = s), (bestKey = k);
		}
		if (!best) break;
		best.type = 'G';
		used.add(best.name);
		out.push(best.name);
	}
	return out;
}

/** The star nearest the middle of the map that is not a home star. */
export function pickGuarded(stars: MapStar[], homes: string[]): string | null {
	const n = stars.length || 1;
	const mx = stars.reduce((s, x) => s + x.x, 0) / n, my = stars.reduce((s, x) => s + x.y, 0) / n;
	let best: MapStar | null = null;
	for (const s of stars) if (!homes.includes(s.name) && (!best || Math.hypot(s.x - mx, s.y - my) < Math.hypot(best.x - mx, best.y - my))) best = s;
	return best ? best.name : null;
}

/** `count` clouds of 2 to 6 overlapping discs, in the gaps (never over a star or an entry). */
export function makeClouds(rnd: Rnd, stars: MapStar[], entries: Pt[], count: number): MapDisc[] {
	const pts: Pt[] = stars.map((s) => [s.x, s.y] as Pt).concat(entries);
	if (!pts.length) return [];
	const g = gridOf(pts, 2);
	const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
	const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
	const clear = (x: number, y: number, r: number) => {
		const cx = Math.floor(x / 2), cy = Math.floor(y / 2);
		for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (const j of g.get(key(cx + dx, cy + dy)) || []) if (dist([x, y], pts[j]) <= r + 0.35) return false;
		return true;
	};
	const out: MapDisc[] = [];
	for (let c = 0; c < count; c++) {
		let x = 0, y = 0, r = 0, ok = false;
		for (let t = 0; t < 60 && !ok; t++) {
			x = rnd.uniform(x0, x1);
			y = rnd.uniform(y0, y1);
			r = rnd.uniform(0.7, 1.4);
			ok = clear(x, y, r);
		}
		if (!ok) continue;
		const discs: MapDisc[] = [{ x: r3(x), y: r3(y), r: r2(r) }];
		const more = rnd.int(1, 5);
		for (let k = 0; k < more; k++) {
			const last = discs[discs.length - 1];
			const ang = rnd.uniform(0, 2 * Math.PI), rr = rnd.uniform(0.6, 1.3), step = (last.r + rr) * 0.6;
			const nx = last.x + step * Math.cos(ang), ny = last.y + step * Math.sin(ang);
			if (clear(nx, ny, rr)) discs.push({ x: r3(nx), y: r3(ny), r: r2(rr) });
		}
		out.push(...discs);
	}
	return out;
}

// -- choosing the best of a few layouts ---------------------------------------------------------------------------

/** Stars no entry reaches by hops of at most command range. */
export function unreachable(stars: MapStar[], entries: Pt[]): number {
	const pts: Pt[] = stars.map((s) => [s.x, s.y]);
	const g = gridOf(pts, COMMAND_RANGE);
	const near = (p: Pt) => {
		const cx = Math.floor(p[0] / COMMAND_RANGE), cy = Math.floor(p[1] / COMMAND_RANGE), out: number[] = [];
		for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (const j of g.get(key(cx + dx, cy + dy)) || []) if (dist(p, pts[j]) <= COMMAND_RANGE + 1e-9) out.push(j);
		return out;
	};
	let worst = 0;
	for (const e of entries) {
		const seen = new Set(near(e)), todo = [...seen];
		while (todo.length) for (const j of near(pts[todo.pop()!])) if (!seen.has(j)) seen.add(j), todo.push(j);
		worst = Math.max(worst, pts.length - seen.size);
	}
	return worst;
}

/** 0 when every entry has as many stars within 8 and within 16 units as the others. */
export function unevenness(stars: MapStar[], entries: Pt[]): number {
	let out = 0;
	for (const r of [8, 16]) {
		const c = entries.map((e) => stars.filter((s) => dist(e, [s.x, s.y]) <= r).length);
		const hi = Math.max(1, ...c);
		out += (hi - Math.min(...c)) / hi;
	}
	return out;
}

/** Would the server warn of an uneven start? (fewer than 0.6 of the most stars within 8 or 16 units) */
const uneven = (stars: MapStar[], entries: Pt[]) =>
	[8, 16].some((r) => {
		const c = entries.map((e) => stars.filter((s) => dist(e, [s.x, s.y]) <= r).length);
		return Math.max(...c) > 0 && Math.min(...c) < 0.6 * Math.max(...c);
	});

export type GenOptions = { auto?: boolean; name?: string; clouds?: number; prefix?: string; odds?: StarOdds; author?: string };

/** A format-2 map. With `auto`, the most even of up to 8 layouts. Throws an Error with a message for bad limits. */
export function generate(nStars: number, maxPlayers: number, seed: string | number = Math.random(), o: GenOptions = {}): StarMap {
	const auto = o.auto ?? true;
	if (!(nStars >= MIN_STARS && nStars <= MAX_STARS)) throw new Error(`number of stars: ${MIN_STARS} to ${MAX_STARS}`);
	if (!(maxPlayers >= 2 && maxPlayers <= MAX_PLAYERS)) throw new Error(`players: 2 to ${MAX_PLAYERS}`);
	if (nStars < 3 * maxPlayers) throw new Error('at least 3 stars per player');
	const base = rng(seed);
	let best: StarMap | null = null, bestScore = Infinity;
	for (let attempt = 0; attempt < 8; attempt++) {
		const rnd = rng(`${base.random()}-${attempt}`);
		const pts = scatter(rnd, nStars), types = starTypes(rnd, nStars, o.odds), names = catalogueNames(rnd, nStars, o.prefix);
		const stars = pts.map((p, i) => ({ name: names[i], x: p[0], y: p[1], type: types[i] }));
		const m: StarMap = {
			format: 2, id: '', name: o.name || `Random map (${nStars} stars)`, author: o.author || '',
			description: `Generated: ${nStars} stars for up to ${maxPlayers} players.`, max_players: maxPlayers,
			stars, clouds: [], entries: [], home_stars: [], guarded: null,
		};
		if (!auto) return m;
		autopick(m, ['entries', 'homes', 'guarded', 'clouds'], rnd, o.clouds);
		const ents = m.entries.map((e) => [e.x, e.y] as Pt);
		const lost = unreachable(m.stars, ents);
		const score = (lost ? 100 + lost : 0) + unevenness(m.stars, ents);
		if (score < bestScore) (best = m), (bestScore = score);
		if (!lost && !uneven(m.stars, ents)) break;
	}
	return best!;
}

export type Pick = 'entries' | 'homes' | 'guarded' | 'clouds';

/** Let the generator pick some of: entries, home stars, the guarded star, clouds, for a map being edited. Changes `m`;
 *  throws an Error with a message when it can't. */
export function autopick(m: StarMap, what: Pick[], rnd: Rnd = rng(), nClouds?: number): StarMap {
	const pts: Pt[] = m.stars.map((s) => [s.x, s.y]);
	if (pts.length < 3) throw new Error('the map needs stars first');
	if (what.includes('entries')) {
		if (!(m.max_players >= 2 && m.max_players <= MAX_PLAYERS)) throw new Error(`players: 2 to ${MAX_PLAYERS}`);
		m.entries = pickEntries(pts, m.max_players, rnd).map(([x, y]) => ({ x, y }));
	}
	const ents = m.entries.map((e) => [e.x, e.y] as Pt);
	if (what.includes('homes') && ents.length) m.home_stars = pickHomes(m.stars, ents);
	if (what.includes('guarded')) m.guarded = pickGuarded(m.stars, m.home_stars);
	if (what.includes('clouds')) m.clouds = makeClouds(rnd, m.stars, ents, nClouds ?? Math.max(1, Math.round(pts.length / 7)));
	return m;
}
