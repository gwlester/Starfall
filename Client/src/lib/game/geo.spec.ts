import { describe, expect, it } from 'vitest';
import { Geo, cloudOutline, fit, hash01, toScreen, toWorld, zoomAt, type Pt } from './geo.ts';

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
