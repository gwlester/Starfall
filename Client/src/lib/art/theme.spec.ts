import { describe, expect, it } from 'vitest';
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
