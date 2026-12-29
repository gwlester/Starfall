// Map geometry. World coordinates are real map units (east and north positive; fleets go 2 to 8 of them a turn).
// The map is drawn at S pixels per unit with y flipped; the camera maps those pixels to the screen.

export type Pt = [number, number];
export interface XY { x: number; y: number }
export interface Cam { x: number; y: number; k: number }

export const S = 48;
export const MARGIN = 1.6;

/** How a player sees the map: turned over the diagonal first (top left stays), then left to right and top to bottom. Any of the 8 ways round. */
export interface Flip { d: boolean; h: boolean; v: boolean }
export const AS_IT_IS: Flip = { d: false, h: false, v: false };
/** The map as it is seen now, flipped once more. */
export function flipped(f: Flip, how: keyof Flip): Flip {
	return how === 'h' ? { ...f, h: !f.h } : how === 'v' ? { ...f, v: !f.v } : { d: !f.d, h: f.v, v: f.h };
}
export const flipText = (f: Flip): string => (['d', 'h', 'v'] as const).filter((k) => f[k]).join('');
export const flipFrom = (t: string | null): Flip => ({ d: !!t?.includes('d'), h: !!t?.includes('h'), v: !!t?.includes('v') });

export class Geo {
	constructor(public bounds: number[], public flip: Flip = AS_IT_IS) {}
	/** World units to map pixels. */
	px(p: Pt): XY {
		let x = (p[0] - this.bounds[0] + MARGIN) * S, y = (this.bounds[3] - p[1] + MARGIN) * S;
		if (this.flip.d) [x, y] = [y, x];
		return { x: this.flip.h ? this.w - x : x, y: this.flip.v ? this.h - y : y };
	}
	/** Map pixels to world units. */
	units(q: XY): Pt {
		let x = this.flip.h ? this.w - q.x : q.x, y = this.flip.v ? this.h - q.y : q.y;
		if (this.flip.d) [x, y] = [y, x];
		return [x / S + this.bounds[0] - MARGIN, this.bounds[3] + MARGIN - y / S];
	}
	private side(i: number): number {
		return (this.bounds[i + 2] - this.bounds[i] + 2 * MARGIN) * S;
	}
	get w(): number {
		return this.side(this.flip.d ? 1 : 0);
	}
	get h(): number {
		return this.side(this.flip.d ? 0 : 1);
	}
}

export const toScreen = (c: Cam, p: XY): XY => ({ x: (p.x - c.x) * c.k, y: (p.y - c.y) * c.k });
export const toWorld = (c: Cam, sx: number, sy: number): XY => ({ x: sx / c.k + c.x, y: sy / c.k + c.y });

/** The camera that shows the whole map in a w x h area. */
export function fit(g: Geo, w: number, h: number): Cam {
	const k = Math.min(w / g.w, h / g.h) * 0.97;
	return { k, x: -(w / k - g.w) / 2, y: -(h / k - g.h) / 2 };
}

/** Typed coordinates, as the game writes them: "(\u22124.3, 7.5)", with or without brackets; null when they are none. */
/** The way a fleet flies this turn: along `route` from `from`, up to its first stop. */
export function thisTurn(from: Pt, route: Pt[], stops: Pt[]): Pt[] {
	const end = stops[0], way: Pt[] = [from];
	if (!end) return way;
	for (const p of route) {
		const a = way[way.length - 1], len = Math.hypot(p[0] - a[0], p[1] - a[1]);
		// (the stop lies on this part of the way, give or take the rounding of what the server sends)
		if (Math.hypot(end[0] - a[0], end[1] - a[1]) + Math.hypot(p[0] - end[0], p[1] - end[1]) <= len + 0.02) break;
		way.push(p);
	}
	return [...way, end];
}
/** The place after so many percent of a way. */
export function along(way: Pt[], percent: number): Pt {
	const parts = way.slice(1).map((p, i) => Math.hypot(p[0] - way[i][0], p[1] - way[i][1]));
	let left = (parts.reduce((a, b) => a + b, 0) * percent) / 100;
	for (let i = 0; i < parts.length; i++) {
		if (left <= parts[i] && parts[i] > 0) return [way[i][0] + ((way[i + 1][0] - way[i][0]) * left) / parts[i], way[i][1] + ((way[i + 1][1] - way[i][1]) * left) / parts[i]];
		left -= parts[i];
	}
	return way[way.length - 1];
}

export function parsePoint(t: string): Pt | null {
	const m = /^\s*\(?\s*([-+]?\d*\.?\d+)\s*[,;\s]\s*([-+]?\d*\.?\d+)\s*\)?\s*$/.exec(t.replace(/[\u2212\u2013]/g, '-'));
	return m ? [+m[1], +m[2]] : null;
}
/** Is the point on the part of space the map shows? */
export const onMap = (bounds: number[], p: Pt): boolean => [0, 1].every((i) => p[i] >= bounds[i] - MARGIN && p[i] <= bounds[i + 2] + MARGIN);

/** The camera moved, at the same zoom, so that map pixel `q` is in the middle of a w x h area; as it is when `q` is well inside it already. */
export function bring(c: Cam, q: XY, w: number, h: number, edge = 60): Cam {
	const s = toScreen(c, q);
	return s.x >= edge && s.x <= w - edge && s.y >= edge && s.y <= h - edge ? c : { k: c.k, x: q.x - w / 2 / c.k, y: q.y - h / 2 / c.k };
}

/** Zoom by f around screen point (sx, sy), within [lo, hi]. */
export function zoomAt(c: Cam, sx: number, sy: number, f: number, lo = 0.2, hi = 4): Cam {
	const w = toWorld(c, sx, sy), k = Math.max(lo, Math.min(hi, c.k * f));
	return { k, x: w.x - sx / k, y: w.y - sy / k };
}

/** Six-sided cells (flat-topped, centres 1 unit apart) to the outline(s) of their union, in world units. */
export function cloudOutline(centres: Pt[]): Pt[][] {
	// every corner lies on a lattice of R/2 across and 1/2 up, so snapping to it joins shared corners exactly
	const R = 1 / Math.sqrt(3), key = (p: Pt) => `${Math.round(p[0] / (R / 2))},${Math.round(p[1] * 2)}`;
	const edges = new Map<string, { a: Pt; b: Pt }>();
	for (const [cx, cy] of centres) {
		const v: Pt[] = Array.from({ length: 6 }, (_, i) => [cx + R * Math.cos((i * Math.PI) / 3), cy + R * Math.sin((i * Math.PI) / 3)]);
		for (let i = 0; i < 6; i++) {
			const a = v[i], b = v[(i + 1) % 6], back = key(b) + '>' + key(a);
			if (edges.has(back)) edges.delete(back); // shared with a neighbour: inside the cloud
			else edges.set(key(a) + '>' + key(b), { a, b });
		}
	}
	const next = new Map<string, { a: Pt; b: Pt }>();
	for (const e of edges.values()) next.set(key(e.a), e);
	const loops: Pt[][] = [];
	while (next.size) {
		const [k0, first] = next.entries().next().value!;
		next.delete(k0);
		const loop: Pt[] = [first.a];
		let e = first;
		for (let guard = 0; guard < 10000; guard++) {
			const n = next.get(key(e.b));
			if (!n) break;
			next.delete(key(e.b));
			loop.push(n.a);
			e = n;
		}
		loops.push(loop);
	}
	return loops;
}

/** A disc of a cloud: centre, radius and (optional) the number of sides the engine uses for it. */
export type Disc = [number, number, number, number?];

/** True when the discs are six-sided, as on the original board (not circles). */
export const isHexCloud = (c: number[][]): boolean => c.every((d) => d.length < 3 || d[3] === 6);

/** The outline(s) of a union of discs, as point loops (counter-clockwise), in world units. */
export function discOutline(discs: Disc[], step = 0.15): Pt[][] {
	const TAU = Math.PI * 2;
	const arcs: { pts: Pt[]; a: Pt; b: Pt }[] = [];
	const loops: Pt[][] = [];
	discs.forEach(([x, y, r], i) => {
		const cover: [number, number][] = [];
		for (let j = 0; j < discs.length; j++) {
			if (j === i) continue;
			const [x2, y2, r2] = discs[j], d = Math.hypot(x2 - x, y2 - y);
			if (d >= r + r2 || d + r2 <= r) continue; // apart, or j inside i
			if (d + r <= r2) { if (d + r < r2 || j < i) return; continue; } // i inside j (equal discs: keep one)
			const phi = Math.atan2(y2 - y, x2 - x), al = Math.acos(Math.min(1, Math.max(-1, (r * r + d * d - r2 * r2) / (2 * r * d))));
			let lo = (phi - al) % TAU;
			if (lo < 0) lo += TAU;
			const hi = lo + 2 * al;
			if (hi > TAU) cover.push([lo, TAU], [0, hi - TAU]);
			else cover.push([lo, hi]);
		}
		const at = (t: number): Pt => [x + r * Math.cos(t), y + r * Math.sin(t)];
		const sample = (a: number, b: number): Pt[] => {
			const k = Math.max(2, Math.ceil((b - a) / step) + 1);
			return Array.from({ length: k }, (_, q) => at(a + ((b - a) * q) / (k - 1)));
		};
		if (!cover.length) { loops.push(sample(0, TAU).slice(0, -1)); return; }
		cover.sort((p, q) => p[0] - q[0]);
		const merged: [number, number][] = [];
		for (const c of cover) {
			if (merged.length && c[0] <= merged[merged.length - 1][1]) merged[merged.length - 1][1] = Math.max(merged[merged.length - 1][1], c[1]);
			else merged.push([...c]);
		}
		const free: [number, number][] = [];
		let t = 0;
		for (const [lo, hi] of merged) { if (lo > t) free.push([t, lo]); t = Math.max(t, hi); }
		if (t < TAU) free.push([t, TAU]);
		if (free.length > 1 && free[0][0] === 0 && free[free.length - 1][1] === TAU) { // join across angle 0
			const last = free.pop()!;
			free[0] = [last[0], free[0][1] + TAU];
		}
		for (const [a, b] of free) if (b - a > 1e-9) { const pts = sample(a, b); arcs.push({ pts, a: pts[0], b: pts[pts.length - 1] }); }
	});
	const left = new Set(arcs.map((_, i) => i));
	while (left.size) {
		const first = left.values().next().value as number;
		left.delete(first);
		const loop: Pt[] = [...arcs[first].pts.slice(0, -1)];
		let end = arcs[first].b;
		for (let guard = 0; guard < arcs.length; guard++) {
			let best = -1, bd = 1e-3;
			for (const k of left) { const d = Math.hypot(arcs[k].a[0] - end[0], arcs[k].a[1] - end[1]); if (d < bd) { bd = d; best = k; } }
			if (best < 0) break;
			left.delete(best);
			loop.push(...arcs[best].pts.slice(0, -1));
			end = arcs[best].b;
		}
		loops.push(loop);
	}
	return loops;
}

/** Small stable noise in [0, 1) from a string, so each star pulses on its own rhythm. */
export function hash01(str: string, salt: number): number {
	let h = 2166136261 ^ salt;
	for (let i = 0; i < str.length; i++) {
		h ^= str.charCodeAt(i);
		h = Math.imul(h, 16777619);
	}
	return ((h >>> 0) % 10000) / 10000;
}
