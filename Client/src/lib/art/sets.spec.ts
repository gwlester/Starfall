import { describe, expect, it } from 'vitest';
import { ART_SETS, PLANETS, RACES, SHIP_TYPES } from './sets.js';

describe('art sets', () => {
	it('has the four sets, Minimalistic first (the default)', () => {
		expect(ART_SETS.map((a) => a.id)).toEqual(['minimal', 'hitech', 'retro', 'parchment']);
	});
	it.each(ART_SETS.map((a) => [a.id, a]))('%s draws every picture as SVG', (_id, a) => {
		for (const t of SHIP_TYPES) expect(a.ship(t, '#ff0000')).toMatch(/^<svg /);
		for (const r of RACES) expect(a.emblem(r, '#00ff00')).toMatch(/^<svg /);
		for (const p of PLANETS) expect(a.planet(p)).toMatch(/^<svg /);
		for (const c of ['blue', 'green', 'yellow', 'orange', 'red']) expect(a.star(c)).toContain((a.starColors as Record<string, string>)[c]);
		for (const k of ['bg', 'panel', 'border', 'text', 'muted', 'accent', 'ok', 'err', 'button', 'buttonText']) expect((a.ui as Record<string, string>)[k]).toBeTruthy();
	});
});
