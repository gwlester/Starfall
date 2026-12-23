// Map geometry. World coordinates are real map units (east and north positive; 1.0 = one hex of the old board).
// The map is drawn at S pixels per unit with y flipped; the camera maps those pixels to the screen.

export type Pt = [number, number];
export interface XY { x: number; y: number }
export interface Cam { x: number; y: number; k: number }

export const S = 48;
export const MARGIN = 1.6;

export class Geo {
	constructor(public bounds: number[]) {}
	/** World units to map pixels. */
	px(p: Pt): XY {
		return { x: (p[0] - this.bounds[0] + MARGIN) * S, y: (this.bounds[3] - p[1] + MARGIN) * S };
	}
	/** Map pixels to world units. */
	units(q: XY): Pt {
		return [q.x / S + this.bounds[0] - MARGIN, this.bounds[3] + MARGIN - q.y / S];
	}
	get w(): number {
		return (this.bounds[2] - this.bounds[0] + 2 * MARGIN) * S;
	}
	get h(): number {
		return (this.bounds[3] - this.bounds[1] + 2 * MARGIN) * S;
	}
}

export const toScreen = (c: Cam, p: XY): XY => ({ x: (p.x - c.x) * c.k, y: (p.y - c.y) * c.k });
export const toWorld = (c: Cam, sx: number, sy: number): XY => ({ x: sx / c.k + c.x, y: sy / c.k + c.y });

/** The camera that shows the whole map in a w x h area. */
export function fit(g: Geo, w: number, h: number): Cam {
	const k = Math.min(w / g.w, h / g.h) * 0.97;
	return { k, x: -(w / k - g.w) / 2, y: -(h / k - g.h) / 2 };
}

/** Zoom by f around screen point (sx, sy), within [lo, hi]. */
export function zoomAt(c: Cam, sx: number, sy: number, f: number, lo = 0.2, hi = 4): Cam {
	const w = toWorld(c, sx, sy), k = Math.max(lo, Math.min(hi, c.k * f));
	return { k, x: w.x - sx / k, y: w.y - sy / k };
}

/** Hex cells (flat-topped, centres 1 unit apart) to the outline(s) of their union, in world units. */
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

/** Small stable noise in [0, 1) from a string, so each star pulses on its own rhythm. */
export function hash01(str: string, salt: number): number {
	let h = 2166136261 ^ salt;
	for (let i = 0; i < str.length; i++) {
		h ^= str.charCodeAt(i);
		h = Math.imul(h, 16777619);
	}
	return ((h >>> 0) % 10000) / 10000;
}
