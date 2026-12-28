import { describe, expect, it, vi } from 'vitest';
import type { Game } from './game.svelte.ts';
import { Orders } from './orders.svelte.ts';
import { Words, asOf, basesText, standingSummary, statText, wayText } from './text.ts';

describe('foresight and deception', () => {
	it('is told in words', () => {
		const w = new Words({ turn: 5, me: { id: 'p1', entry: [0, 0], techs: [] }, players: [{ id: 'p2', side_name: 'Alp' }], fleets: [] });
		const say = (e: Record<string, unknown>) => w.reportLines([{ star: 'Vega', ...e } as never]);
		expect(say({ type: 'charts_traded', by: 'p2', stars: [], news: ['Mira', 'Wolf'] })).toEqual(["Alp had newer reports of the stars 'Mira' and 'Wolf' (at 'Vega')."]);
		expect(say({ type: 'charts_traded', by: 'p2', stars: ['Mira'] })).toHaveLength(1);
		expect(say({ type: 'charts_traded', by: 'p2', stars: ['Mira'], news: ['Wolf'] })).toHaveLength(2);
		expect(say({ type: 'caught_in_well', fleet_owner: 'p2', ships: {}, dim: 'armed' })[0]).toContain('(some warships)');
		expect([{}, { bound_for: '' }, { bound_for: 'Vega' }, { bound_for: [1, 2], came_from: '' }, { came_from: 'Mira', bound_for: 'Vega' }, { came_from: 'Mira' }].map(wayText))
			.toEqual(['', 'destination unknown', "on its way to 'Vega'", 'origin unknown, on its way to (1.0, 2.0)', "came from 'Mira', on its way to 'Vega'", "came from 'Mira'"]);
		expect([asOf(undefined), asOf({}), asOf({ seen: 0 }), asOf({ seen: 4 })]).toEqual(['', '', 'never seen by you', 'as of turn 4']);
		expect([basesText({}), basesText({ missile_bases: 1, adv_missile_bases: 2 })]).toEqual(['', ', 1 missile base, 2 advanced missile bases']);
		expect(standingSummary({ signals: 'weaker', course: 'Vega', origin: 'Mira' })).toBe("look half as big; forecasts show it going to 'Vega'; forecasts show it coming from 'Mira'");
	});
	it('adds up others without claiming to know everything', () => {
		const r = { points: 14, colonies: 6, stars: 5, population: 90, counted: 2, oldest: 23 };
		expect(statText(r, 40)).toBe('at least 14 points: 6 colonies at 5 stars, 90 million people at the 2 you could count; the oldest report is from turn 23');
		expect(statText({ ...r, points: 1, colonies: 1, stars: 1, counted: 0, oldest: 40 }, 40)).toBe('at least 1 point: 1 colony at 1 star');
		expect(statText({ ...r, counted: 6, oldest: 40 }, 40)).toContain('90 million people in all');
	});
	it('orders are saved and read again', () => {
		const g = { id: 'g1', call: vi.fn(async () => ({ ok: true })), refreshView: vi.fn(async () => {}) } as unknown as Game, o = new Orders(g, 0);
		o.setStanding({ signals: 'stronger', course: 'Vega', origin: 'Mira' }, 'f1');
		const again = new Orders(g, 0);
		again.sync({ turn: 1, pending: o.list() });
		expect(again.fstand).toEqual({ f1: { signals: 'stronger', course: 'Vega', origin: 'Mira' } });
		o.stop(); again.stop();
	});
});
