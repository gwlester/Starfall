import { describe, expect, it } from 'vitest';
import { bring, onMap, parsePoint, AS_IT_IS, Geo, flipFrom, flipText, flipped, type Flip, cloudOutline, discOutline, isHexCloud, fit, hash01, toScreen, toWorld, zoomAt, type Pt } from './geo.ts';

describe('geometry', () => {
	const g = new Geo([-10, -5, 10, 5]);
	it('maps world units to pixels and back, y flipped', () => {
		const p = g.px([-10, 5]);
		expect(p.x).toBeCloseTo(1.6 * 48);
		expect(p.y).toBeCloseTo(1.6 * 48);
		expect(g.px([0, 0]).y).toBeGreaterThan(g.px([0, 1]).y);
		const back = g.units(g.px([3.5, -2]));
		expect(back[0]).toBeCloseTo(3.5);
		expect(back[1]).toBeCloseTo(-2);
	});
	it('reads coordinates as the game writes them', () => {
		for (const t of ['(\u22124.3, 7.5)', '-4.3,7.5', ' -4.3 7.5 ', '(\u20134.3; +7.5)']) expect(parsePoint(t)).toEqual([-4.3, 7.5]);
		for (const t of ['', 'Vega', '4', '4, 5, 6', '4, x']) expect(parsePoint(t)).toBe(null);
		expect(onMap([-10, -5, 10, 5], [11, 5])).toBe(true);
		expect(onMap([-10, -5, 10, 5], [0, 7])).toBe(false);
	});
	it('brings a point into sight, and leaves the map alone when it is', () => {
		const c = { x: 0, y: 0, k: 2 };
		expect(bring(c, { x: 100, y: 100 }, 400, 400)).toBe(c);
		expect(toScreen(bring(c, { x: 900, y: 5 }, 400, 300), { x: 900, y: 5 })).toEqual({ x: 200, y: 150 });
	});
	it('flips every way round and back, clicks included', () => {
		const at = (f: Flip, p: Pt) => { const q = new Geo([-10, -5, 10, 5], f).px(p); return [Math.round(q.x), Math.round(q.y)]; };
		const p: Pt = [3.5, -2], [x, y] = at(AS_IT_IS, p);
		expect(at(flipped(AS_IT_IS, 'h'), p)).toEqual([Math.round(g.w) - x, y]);
		expect(at(flipped(AS_IT_IS, 'v'), p)).toEqual([x, Math.round(g.h) - y]);
		expect(at(flipped(AS_IT_IS, 'd'), p)).toEqual([y, x]);
		const seen = new Set<string>();
		for (const a of ['', 'd']) for (const b of ['', 'h']) for (const c of ['', 'v']) {
			const f = flipFrom(a + b + c), s = new Geo([-10, -5, 10, 5], f), now = s.px(p), u = s.units(now);
			expect(flipText(f)).toBe(a + b + c);
			expect(u[0]).toBeCloseTo(3.5);
			expect(u[1]).toBeCloseTo(-2);
			seen.add(at(f, p).join());
			expect([s.w, s.h]).toEqual(f.d ? [g.h, g.w] : [g.w, g.h]);
			for (const how of ['h', 'v', 'd'] as const) {                 // each flips what is seen now, and twice is as before
				const next = new Geo(s.bounds, flipped(f, how)).px(p);
				expect(next.x).toBeCloseTo(how === 'h' ? s.w - now.x : how === 'd' ? now.y : now.x);
				expect(next.y).toBeCloseTo(how === 'v' ? s.h - now.y : how === 'd' ? now.x : now.y);
				expect(flipped(flipped(f, how), how)).toEqual(f);
			}
		}
		expect(seen.size).toBe(8);
		expect(flipFrom(null)).toEqual(AS_IT_IS);
	});
	it('fits the map into an area and zooms around a point', () => {
		const c = fit(g, 800, 600);
		const tl = toScreen(c, { x: 0, y: 0 }), br = toScreen(c, { x: g.w, y: g.h });
		expect(tl.x).toBeGreaterThanOrEqual(0);
		expect(br.x).toBeLessThanOrEqual(800);
		expect(br.y).toBeLessThanOrEqual(600);
		const z = zoomAt(c, 100, 100, 2);
		expect(z.k).toBeCloseTo(c.k * 2);
		const a = toWorld(c, 100, 100), b = toWorld(z, 100, 100);
		expect(b.x).toBeCloseTo(a.x);
		expect(b.y).toBeCloseTo(a.y);
		expect(zoomAt(c, 0, 0, 1000).k).toBe(4);
	});
	it('outlines a cloud of six-sided cells as one loop', () => {
		expect(cloudOutline([[0, 0]])).toHaveLength(1);
		expect(cloudOutline([[0, 0]])[0]).toHaveLength(6);
		const two: Pt[] = [[0, 0], [0, 1]]; // neighbours: the shared edge disappears
		expect(cloudOutline(two)[0]).toHaveLength(10);
		const three: Pt[] = [[0, 0], [0.866, 0.5], [0, 1]];
		expect(cloudOutline(three)).toHaveLength(1);
		expect(cloudOutline([[0, 0], [5, 5]])).toHaveLength(2); // apart: two loops
	});
	it('gives stable noise', () => {
		expect(hash01('Vega', 5)).toBe(hash01('Vega', 5));
		expect(hash01('Vega', 5)).not.toBe(hash01('Vega', 9));
		expect(hash01('x', 1)).toBeGreaterThanOrEqual(0);
		expect(hash01('x', 1)).toBeLessThan(1);
	});
});

describe('disc clouds', () => {
	it('one disc is one round loop', () => {
		const [loop] = discOutline([[0, 0, 1]]);
		expect(loop.length).toBeGreaterThan(30);
		for (const p of loop) expect(Math.hypot(p[0], p[1])).toBeCloseTo(1, 6);
	});
	it('two overlapping discs make one outline with nothing inside the union', () => {
		const loops = discOutline([[0, 0, 1], [1.5, 0, 1]]);
		expect(loops.length).toBe(1);
		for (const p of loops[0]) {
			const d1 = Math.hypot(p[0], p[1]), d2 = Math.hypot(p[0] - 1.5, p[1]);
			expect(Math.min(d1, d2)).toBeGreaterThan(0.999);
		}
		expect(Math.max(...loops[0].map((p) => p[0]))).toBeCloseTo(2.5, 2);
	});
	it('a disc inside another adds nothing; apart discs make two loops', () => {
		expect(discOutline([[0, 0, 2], [0.5, 0, 0.5]]).length).toBe(1);
		expect(discOutline([[0, 0, 1], [5, 0, 1]]).length).toBe(2);
	});
	it('six-sided clouds are told apart', () => {
		expect(isHexCloud([[0, 0, 0.577, 6]])).toBe(true);
		expect(isHexCloud([[0, 0, 1]])).toBe(false);
	});
});
