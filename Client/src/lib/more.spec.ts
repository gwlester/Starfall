import { describe, expect, it } from 'vitest';
import type { Json } from './api.ts';
import { NO_FILTER, SORTS, applyFilter, choices, openSeatsOf } from './gamefilter.ts';
import { gameState, timeLeft } from './lobby.ts';
import * as mapgen from './maps/mapgen.ts';
import { openingCost, planSummary, plansFrom } from './game/production.ts';

// Missing and odd data: what old games, small maps and empty lists look like to the plain modules.
describe('filters on games with little data', () => {
	const bare = [{ id: 'a' }, { id: 'b', name: 'B', created: 5, started: 4, last_turn_at: 3, deadline: 9, seats: [{ kind: 'open' }, { kind: 'ai' }], map: { id: 'original', name: 'Original map' }, settings: { scenario: 'space_gamer_2' }, visibility: 'invite' }, { id: 'c', created: 5, deadline: 8 }] as Json[];
	it('still sorts them', () => {
		for (const { id } of SORTS) expect(applyFilter(bare, { ...NO_FILTER, sort: id as never })).toHaveLength(3);
	});
	it('counts what they lack as the usual', () => {
		expect(openSeatsOf({})).toBe(0);
		const ids = (f: Json) => applyFilter(bare, { ...NO_FILTER, ...f } as never).map((g) => g.id).sort();
		expect(ids({ scenario: ['standard'] })).toEqual(['a', 'c']);
		expect(ids({ visibility: ['public'] })).toEqual(['a', 'c']);
		expect(ids({ seats: [2] })).toEqual(['b']);
		expect(ids({ ai: ['with'] })).toEqual(['b']);
		expect(ids({ ai: ['without'] })).toEqual(['a', 'c']);
		expect(ids({ mapKind: ['builtin'] }).length).toBeLessThanOrEqual(3);
		expect(choices(bare).seats).toContain(2);
	});
});

describe('words for games', () => {
	it('says how much time is left, down to nothing', () => {
		expect(timeLeft(100, false, 100)).toBeTruthy();
		expect(timeLeft(160, false, 100)).toContain('under 1 h');
		expect(gameState({ status: 'lobby', seats: [] })).toBeTruthy();
	});
});

describe('the map generator at its limits', () => {
	const m = () => mapgen.generate(12, 2, 7, {});
	it('refuses numbers it cannot do', () => {
		expect(() => mapgen.generate(3, 2)).toThrow('number of stars');
		expect(() => mapgen.generate(40, 99)).toThrow('players');
		expect(() => mapgen.autopick({ ...m(), max_players: 1 } as never, ['entries'])).toThrow('players');
	});
	it('picks one thing at a time', () => {
		const a = m();
		expect(mapgen.autopick(structuredClone(a), ['entries']).entries).toHaveLength(2);
		expect(mapgen.autopick(structuredClone(a), ['homes']).home_stars).toHaveLength(2);
		expect(mapgen.autopick(structuredClone(a), ['guarded'])).toHaveProperty('guarded');
		expect(mapgen.autopick(structuredClone(a), ['clouds']).clouds.length).toBeGreaterThan(0);
	});
	it('can leave the picking to the creator', () => {
		const a = mapgen.generate(20, 3, 5, { auto: false });
		expect(a.home_stars ?? []).toHaveLength(0);
		expect(a.stars).toHaveLength(20);
	});
	it('makes the same map from the same number, for many sizes', () => {
		for (let seed = 1; seed < 8; seed++) expect(mapgen.generate(10 + seed * 6, 2 + seed, seed)).toEqual(mapgen.generate(10 + seed * 6, 2 + seed, seed));
	});
});

describe('production plans without orders', () => {
	const P = { techs: [], costs: { ships: { scout: { cost: 3, pair: 5 }, corvette: { cost: 8, pair: null } }, installations: {} }, colonies: [{ star: 'Alcor', planet: 0, techs: [], research: [] }], order: [{ star: 'Alcor', planet: 0, emigrate: 3, ships: { scout: 2, corvette: 0 }, installations: {}, research: { speed_3: 4, cruiser_tech: 0 } }] };
	it('sums up only what is planned', () => {
		const plans = plansFrom(P), line = planSummary(P, plans, P.colonies[0]);
		expect(line).toContain('3 emigrate');
		expect(line).toContain('2 scout');
		expect(line).toContain('4 EDP to speed 3');
		expect(line).not.toContain('corvette');
		expect(line).not.toContain('cruiser');
		expect(openingCost(0, 0, { speed_3: 0 })).toBe(0);
	});
});
