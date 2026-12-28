import { describe, expect, it } from 'vitest';
import { ART_SETS } from './sets.js';
import { parsePicture, themeArt } from './theme.ts';

const SHIP = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28"><path d="M14 3 L24 24 L4 24 Z" fill="currentColor"></path></svg>';

describe('a creator theme as an art set', () => {
	it('keeps the base set for anything the theme leaves alone', () => {
		const A = themeArt({ id: 'x', name: 'Plain', base: 'retro' });
		expect(A.ui.accent).toBe('#ff8f3f');
		expect(A.ship('scout', '#00ff00', 28)).toContain('ellipse');                 // the retro saucer
	});
	it('uses the theme colors, font and pictures', () => {
		const A = themeArt({ id: 'x', name: 'Neon', base: 'minimal', font: 'mono', ui: { accent: '#ff00ff' }, starColors: { yellow: '#ffff00' },
			players: { alp: '#00ff88' }, pictures: { ship_scout: SHIP, star: SHIP.replace('0 0 28 28', '-8 -8 16 16') } });
		expect(A.ui.accent).toBe('#ff00ff');
		expect(A.font).toContain('monospace');
		expect(A.players.alp).toBe('#00ff88');
		const s = A.ship('scout', '#123456', 36);
		expect(s).toContain('width="36"');
		expect(s).toContain('color="#123456"');
		expect(s).toContain('fill="currentColor"');
		expect(A.ship('cruiser', '#123456')).not.toContain('currentColor');          // not uploaded: the base set's
		expect(A.star('yellow', 6)).toContain('color="#ffff00"');
	});
	it('only draws pictures in the cleaned form', () => {
		expect(parsePicture('<svg onload="x()"><circle/></svg>')).toBeNull();
		expect(parsePicture(SHIP)?.vb).toBe('0 0 28 28');
		const A = themeArt({ id: 'x', name: 'Bad', base: 'minimal', pictures: { ship_scout: '<svg onload="alert(1)"></svg>' } });
		expect(A.ship('scout', '#fff')).not.toContain('onload');
	});
	it('styles clouds, routes and range circles', () => {
		const A = themeArt({ id: 'x', name: 'S', base: 'minimal', cloud: { fill: '#ff0000', fill_opacity: 0.3, dash: '2 3' }, route: { color: '#00ff00', width: 3 } });
		expect(A.cloud([[0, 0], [10, 0], [5, 8]])).toContain('fill="#ff0000"');
		expect(A.route([[0, 0], [5, 5]])).toContain('stroke-width="3"');
		expect(A.range(0, 0, 10)).toContain('circle');
	});
});

describe('every part of a theme', () => {
	const P = SHIP.replace('<path', '<g/><path');
	const names = ['background', 'star', 'colony', 'fleet', 'entry', 'planet_terran', 'emblem_alp', 'ship_scout'];
	it('draws each uploaded picture', () => {
		const A = themeArt({ name: 'All', base: 'hitech', ui: { bg: '#010203' }, pictures: Object.fromEntries(names.map((n) => [n, P])) });
		expect(A.id).toBe('theme:draft');
		for (const s of [A.background(10, 20), A.star('yellow'), A.colony('#fff'), A.fleet('#fff', 'A<b>'), A.entry(1, 2), A.planet('terran'), A.emblem('alp', '#fff'), A.ship('scout', '#fff')])
			expect(s).toContain('<g/>');
		expect(A.background(10, 20)).toContain('fill="#010203"');
		expect(A.fleet('#fff', 'A<b>')).toContain('A&lt;b&gt;');
	});
	it('falls back to the base set for each one that is missing', () => {
		const A = themeArt({ name: 'None', base: 'no such set' }), B = ART_SETS[0] as never as Record<string, (...a: unknown[]) => string>;
		expect(A.background(10, 20)).toBe(B.background(10, 20));
		expect(A.colony('#fff')).toBe(B.colony('#fff'));
		expect(A.fleet('#fff', 'A')).toBe(B.fleet('#fff', 'A'));
		expect(A.post('#fff', '3')).toBe(B.post('#fff', '3'));
		expect(A.entry(1, 2)).toBe(B.entry(1, 2));
		expect(A.planet('terran', 28)).toBe(B.planet('terran', 28));
		expect(A.emblem('alp', '#fff', 32)).toBe(B.emblem('alp', '#fff', 32));
		expect(A.label(1, 2, 'x')).toBe(B.label(1, 2, 'x'));
		expect(A.route([[0, 0], [5, 5]])).toBe(B.route([[0, 0], [5, 5]]));
		expect(A.cloud([[0, 0], [10, 0], [5, 8]])).toBe(B.cloud([[0, 0], [10, 0], [5, 8]]));
	});
	it('uses its line styles, with sensible values for those left out', () => {
		const A = themeArt({ name: 'L', base: 'parchment', cloud: { stroke: '#111111' }, route: { dash: '4 2' }, range: { dash: '1 2', opacity: 0.9 } });
		expect(A.light).toBe(true);
		expect(A.cloud([[0, 0], [10, 0], [5, 8]])).toContain('fill="none" fill-opacity="0.2" stroke="#111111"');
		expect(A.route([[0, 0], [5, 5]])).toContain('stroke-width="1.5" stroke-dasharray="4 2"');
		expect(A.range(0, 0, 5)).toContain('stroke-opacity="0.9" stroke-dasharray="1 2"');
		const C = themeArt({ name: 'L', base: 'parchment', range: { color: '#222222', dash: 'none' } });
		expect(C.range(0, 0, 5)).toContain('stroke="#222222" stroke-opacity="0.5"/>');
	});
	it('every built-in set draws a route', () => {
		for (const s of ART_SETS) expect((s as never as { route: (p: number[][]) => string }).route([[0, 0], [5, 5]])).toContain('polyline');
	});
});
