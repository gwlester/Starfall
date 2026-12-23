import { describe, expect, it } from 'vitest';
import { Geo, cloudOutline, discOutline, isHexCloud, fit, hash01, toScreen, toWorld, zoomAt, type Pt } from './geo.ts';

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
	it('outlines a cloud of hex cells as one loop', () => {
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
	it('hex clouds are told apart', () => {
		expect(isHexCloud([[0, 0, 0.577, 6]])).toBe(true);
		expect(isHexCloud([[0, 0, 1]])).toBe(false);
	});
});
