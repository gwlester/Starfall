import { describe, expect, it } from 'vitest';
import { autopick, generate, hull, meanNN, MEAN_GAP, unreachable, type Pt } from './mapgen.ts';

const pts = (m: { stars: { x: number; y: number }[] }) => m.stars.map((s) => [s.x, s.y] as Pt);
const d = (a: Pt, b: Pt) => Math.hypot(a[0] - b[0], a[1] - b[1]);

describe('the map generator', () => {
	it.each([[20, 2], [54, 4], [150, 8], [300, 12]])('%i stars for %i players have the original spacing', (n, players) => {
		const m = generate(n, players, `s${n}`);
		const p = pts(m);
		expect(Math.abs(meanNN(p) - MEAN_GAP)).toBeLessThan(0.15);
		for (let i = 0; i < p.length; i++) for (let j = 0; j < i; j++) expect(d(p[i], p[j])).toBeGreaterThanOrEqual(1);
		expect(new Set(m.stars.map((s) => s.name)).size).toBe(n);
		expect(m.stars.every((s) => s.name.startsWith('SFC '))).toBe(true);
		expect(m.entries).toHaveLength(players);
		expect(new Set(m.home_stars).size).toBe(players);
		expect(m.home_stars.every((h) => m.stars.find((s) => s.name === h)!.type === 'G')).toBe(true);
		expect(m.guarded && !m.home_stars.includes(m.guarded)).toBe(true);
		expect(unreachable(m.stars, m.entries.map((e) => [e.x, e.y]))).toBe(0);
	});

	it('spaces the entries evenly along the perimeter', () => {
		const m = generate(120, 6, 'even');
		const h = hull(pts(m));
		const per = h.reduce((s, a, i) => s + d(a, h[(i + 1) % h.length]), 0);
		const e = m.entries.map((x) => [x.x, x.y] as Pt);
		const gaps = e.map((a, i) => d(a, e[(i + 1) % 6]));
		expect(Math.max(...gaps) - Math.min(...gaps)).toBeLessThan((0.15 * per) / 6);
	});

	it('keeps clouds off stars and entries', () => {
		const m = generate(80, 4, 'clouds');
		const places = pts(m).concat(m.entries.map((e) => [e.x, e.y] as Pt));
		expect(m.clouds.length).toBeGreaterThan(0);
		for (const c of m.clouds) for (const p of places) expect(d([c.x, c.y], p)).toBeGreaterThan(c.r);
	});

	it('is repeatable and has limits', () => {
		expect(generate(40, 2, 1)).toEqual(generate(40, 2, 1));
		expect(generate(40, 2, 1)).not.toEqual(generate(40, 2, 2));
		expect(() => generate(5, 2)).toThrow(/number of stars/);
		expect(() => generate(40, 13)).toThrow(/players/);
		expect(() => generate(10, 4)).toThrow(/3 stars per player/);
		const bare = generate(40, 3, 2, { auto: false });
		expect([bare.entries, bare.home_stars, bare.clouds]).toEqual([[], [], []]);
	});

	it('lets the editor pick what is missing', () => {
		const m = generate(40, 3, 2, { auto: false });
		autopick(m, ['entries', 'homes', 'guarded', 'clouds']);
		expect(m.entries).toHaveLength(3);
		expect(m.home_stars).toHaveLength(3);
		expect(m.guarded).toBeTruthy();
		expect(m.clouds.length).toBeGreaterThan(0);
		expect(() => autopick({ ...m, stars: [] }, ['homes'])).toThrow(/needs stars/);
	});
});
