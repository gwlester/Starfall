import { describe, expect, it, vi } from 'vitest';
import type { Game } from './game.svelte.ts';
import { Orders } from './orders.svelte.ts';
import { boatsText, deckOf } from './production.ts';
import { PLANET, Words, nice, shipsText, stationed } from './text.ts';
import { TOPICS, inGame } from '../help/topics.ts';

describe('boats and carriers', () => {
	it('counts the places on the carriers', () => {
		expect(deckOf({ carrier_1: 2, carrier_4: 1, cruiser: 3 })).toBe(60);
		expect(boatsText({ cruiser: 3 })).toBe('');
		expect(boatsText({ carrier_1: 1, patrol_boat: 9 })).toBe('9 of 10 places for patrol boats taken.');
		expect(boatsText({ carrier_1: 1, patrol_boat: 11 })).toContain('11 of 10 places for patrol boats taken. Boats without a place');
		expect(boatsText({ carrier_2: 1, gunboat: 1 })).toContain('cannot leave');
		expect(boatsText({ patrol_boat: 1 })).toMatch(/^Boats without a place on a carrier cannot leave/);
	});
	it('stay at their star unless something else is with them', () => {
		const at = (ships: object, where: string | null = 'Vega') => stationed({ at: where, ships });
		expect([at({ patrol_boat: 3 }), at({ gunboat: 1, monitor: 2 }), at({ patrol_boat: 1, scout: 0 })]).toEqual([true, true, true]);
		expect([at({ carrier_1: 1, patrol_boat: 3 }), at({ monitor: 1, scout: 1 }), at({ scout: 1 }), at({}), at({ patrol_boat: 3 }, null)]).toEqual([false, false, false, false, false]);
	});
	it('has names for them', () => {
		expect([nice('carrier_3'), nice('carrier_4_tech'), nice('patrol_boat')]).toEqual(['carrier III', 'carrier IV tech', 'patrol boat']);
		expect(shipsText({ carrier_1: 1 })).toBe('1 carrier I');
	});
	it('shows the help with the rule and with the expanded research', () => {
		const t = TOPICS.find((x) => x.id === 'carriers')!, b = TOPICS.find((x) => x.id === 'boats')!;
		expect([{ optional_rules: ['U_carriers'] }, { expanded_tech: true }, { optional_rules: [] }].map((o) => inGame(t, o))).toEqual([true, true, false]);
		expect(inGame(b, { optional_rules: [] })).toBe(true);
	});
});

describe('orbital habitats', () => {
	const w = new Words({ turn: 5, me: { id: 'p1', entry: [0, 0], techs: [] }, players: [], fleets: [] });
	it('are told in words', () => {
		const say = (e: Record<string, unknown>) => w.reportLines([e as never])[0];
		expect(say({ type: 'habitat_unfolded', star: 'Vega', planet: 2 })).toBe("A habitat ship became an orbital habitat at 'Vega' planet 3: room for 20 million people.");
		expect(say({ type: 'habitat_failed', name: 'Ring', star: 'Vega', reason: 'x' })).toBe("Fleet 'Ring' could not unfold its habitat ship at 'Vega': x.");
		expect(say({ type: 'habitat_failed', name: 'Ring', reason: 'x' })).toBe("Fleet 'Ring' could not unfold its habitat ship: x.");
		expect(PLANET.habitat).toBe('orbital habitat');
	});
	it('the order is saved, read again, shown on the card and forgotten with the fleet', () => {
		const g = { id: 'g1', call: vi.fn(async () => ({ ok: true })), refreshView: vi.fn(async () => {}) } as unknown as Game, o = new Orders(g, 0), f = { id: 'f1', at: 'Vega', ships: { habitat_ship: 1 } };
		expect(w.hasOrders(f, o)).toBe(false);
		o.setUnfold('f1', true);
		expect(o.list()).toEqual([{ type: 'unfold', fleet_id: 'f1' }]);
		expect([w.hasOrders(f, o), w.fleetPlan(f, o)]).toEqual([true, ['unfolds a habitat']]);
		const again = new Orders(g, 0);
		again.sync({ turn: 1, pending: o.list() });
		expect(again.unfold).toEqual({ f1: true });
		again.prune(new Set());
		expect(again.list()).toEqual([]);
		o.setDebark('f2', { count: 3, planet: null, want: 'habitat' });
		expect(w.fleetPlan({ id: 'f2', at: 'Vega', ships: {} }, o)).toEqual(['lands 3 on the new habitat']);
	});
});
