import { describe, expect, it, vi } from 'vitest';
import type { Game } from './game.svelte.ts';
import { Orders } from './orders.svelte.ts';
import { illusionsLeft, maskOf, mostAt, planSummary, plansFrom, spend, toOrder } from './production.ts';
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
	it('a mask is paid for at each production, until it is taken off', () => {
		const c = { star: 'Vega', planet: 0, ip: 20, bonus_limit: 0, research: [], population_after_growth: 20, mask_offer: { now: 'weak', cost: 3, kinds: ['weak', 'strong'] } }, bare = { ...c, planet: 1, mask_offer: undefined };
		const P = { techs: [], colonies: [c, bare], costs: { ships: {}, installations: { base: 1 } }, order: [] }, plans = plansFrom(P), o = plans['Vega#0'];
		expect([spend(P, plans, c).total, spend(P, plans, bare).total, mostAt(P, plans, c, 99, (x, n) => (x.installations.base = n))]).toEqual([3, 0, 17]);
		expect(toOrder(P, plans)).toEqual([{ star: 'Vega', planet: 0, mask: 'weak' }, { star: 'Vega', planet: 1 }]);
		o.mask = 'none';
		expect([maskOf(c, o), spend(P, plans, c).total, toOrder(P, plans)[0].mask]).toEqual(['none', 0, 'none']);
		o.mask = 'strong';
		expect(planSummary(P, plans, c)).toContain('3 EDP for a mask (looks strong) (3 of 20 EDP)');
		expect(plansFrom({ ...P, order: toOrder(P, plans) })['Vega#0'].mask).toBe('strong');
	});
	it('illusions are paid for, and there are only so many for all colonies together', () => {
		const c = (planet: number) => ({ star: 'Vega', planet, ip: 30, bonus_limit: 0, research: [], population_after_growth: 20, illusion_offer: { cost: 10, left: 2, most: 10, ships: ['scout'], looks: ['weak'] } });
		const P = { techs: [], colonies: [c(0), c(1)], costs: { ships: {}, installations: {} }, order: [] }, plans = plansFrom(P);
		expect(illusionsLeft(P, plans)).toBe(2);
		plans['Vega#0'].illusions = [{ ship: 'scout', count: 4 }];
		plans['Vega#1'].illusions = [{ star: 'Mira', planet: 0, look: 'weak' }];
		expect([illusionsLeft(P, plans), spend(P, plans, P.colonies[0]).total]).toEqual([0, 10]);
		expect(planSummary(P, plans, P.colonies[0])).toContain('illusion of a fleet of 4 scout');
		expect(planSummary(P, plans, P.colonies[1])).toContain('illusion of a colony at Mira planet 1 that looks weak');
		expect(plansFrom({ ...P, order: toOrder(P, plans) })).toEqual(plans);
		expect(illusionsLeft({ colonies: [] }, {})).toBe(0);
	});
	it('tells how an illusion ends', () => {
		const w = new Words({ turn: 5, me: { id: 'p1', entry: [0, 0], techs: [] }, players: [{ id: 'p2', side_name: 'Alp' }], fleets: [] });
		const say = (e: Record<string, unknown>) => w.reportLines([{ type: 'illusion', star: 'Vega', ...e } as never])[0];
		expect(say({ owner: 'p1', how: 'battle', ships: { cruiser: 5 } })).toBe("Your illusion of a fleet of 5 cruiser at 'Vega' has ended: it was attacked.");
		expect(say({ owner: 'p1', how: 'stood', ships: { cruiser: 5 } })).toContain('it stood there and did nothing');
		expect(say({ owner: 'p1', how: 'settled', planet: 1 })).toBe("Your illusion of a colony at 'Vega' planet 2 has ended: somebody really lives there.");
		expect(say({ owner: 'p2', how: 'siege', planet: 1 })).toBe("The colony at 'Vega' planet 2 was an illusion made by Alp. Nothing was ever there.");
	});
	it('tells how people are won over', () => {
		const w = new Words({ turn: 5, me: { id: 'p1', entry: [0, 0], techs: [] }, players: [{ id: 'p2', side_name: 'Alp' }], fleets: [] });
		const say = (e: Record<string, unknown>) => w.reportLines([{ star: 'Vega', planet: 0, ...e } as never])[0];
		const how = (h: string, by: string, left?: number) => say({ type: 'assimilation', how: h, by, left });
		expect(how('begun', 'p1', 12)).toBe("The people of 'Vega' planet 1 are being won over: 12 more turns.");
		expect(how('begun', 'p2', 1)).toBe("Alp is winning over the people of 'Vega' planet 1: 1 more turn.");
		expect(how('again', 'p1', 12)).toBe("Warships at 'Vega' planet 1: winning over its people starts again (12 more turns).");
		expect([how('done', 'p1', 0), how('done', 'p2', 0)]).toEqual(["The people of 'Vega' planet 1 have been won over: the colony is yours for good.", "Alp has won over the people of 'Vega' planet 1: the colony is lost."]);
		expect([how('stopped', 'p1'), how('stopped', 'p2')]).toEqual(["You no longer try to win over the people of 'Vega' planet 1.", "Alp no longer tries to win over the people of 'Vega' planet 1."]);
		expect(say({ type: 'assimilation_failed' })).toContain('you do not hold that colony');
		expect(say({ type: 'mask_fell' })).toBe("'Vega' planet 1 could not pay for its mask: others see it as it is now.");
	});
	it('orders are saved and read again', () => {
		const g = { id: 'g1', call: vi.fn(async () => ({ ok: true })), refreshView: vi.fn(async () => {}) } as unknown as Game, o = new Orders(g, 0);
		o.setDispel('f7', true);
		o.setDispel('Vega#1', true);
		o.setDispel('f8', true);
		o.setDispel('f8', false);
		o.setAssim('Vega#0', true, false);
		o.setAssim('Mira#1', false, true);
		o.setAssim('Wolf#0', true, false);
		o.setAssim('Wolf#0', false, false);
		o.setStanding({ signals: 'stronger', course: 'Vega', origin: 'Mira' }, 'f1');
		const again = new Orders(g, 0);
		again.sync({ turn: 1, pending: o.list() });
		expect(again.fstand).toEqual({ f1: { signals: 'stronger', course: 'Vega', origin: 'Mira' } });
		expect(again.dispel).toEqual({ f7: true, 'Vega#1': true });
		expect(new Words({ turn: 1, me: {}, players: [], fleets: [] }).hasOrders({ id: 'f7', ships: {} }, again)).toBe(true);
		expect(again.assim).toEqual({ 'Vega#0': true, 'Mira#1': false });
		expect(o.list().filter((x) => x.type === 'assimilate')).toEqual([{ type: 'assimilate', star: 'Vega', planet: 0, stop: false }, { type: 'assimilate', star: 'Mira', planet: 1, stop: true }]);
		o.stop(); again.stop();
	});
});
