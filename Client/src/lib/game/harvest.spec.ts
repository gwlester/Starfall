import { describe, expect, it, vi } from 'vitest';
import type { Game } from './game.svelte.ts';
import { Orders } from './orders.svelte.ts';
import { ckey, mostAt, planSummary, plansFrom, spend, swarmDone, toOrder } from './production.ts';
import { Words, devices } from './text.ts';

const colony = { star: 'Vega', planet: 0, ip: 40, population_after_growth: 20, bonus_limit: 0, research: [], techs: [], swarm_offer: { put: 12, most: 78, cost: 30, pieces: 0, parts: 3, earns: 12 } };
const P = { techs: [], colonies: [colony], costs: { ships: {}, installations: {} }, order: [{ star: 'Vega', planet: 0, swarm: 18 }] };

describe('star harvesting', () => {
	it('is part of a production plan', () => {
		const plans = plansFrom(P), key = ckey(colony);
		expect(plans[key].swarm).toBe(18);
		expect(spend(P, plans, colony).total).toBe(18);
		expect(mostAt(P, plans, colony, 78, (o, n) => (o.swarm = n))).toBe(40);
		expect(toOrder(P, plans)).toEqual([{ star: 'Vega', planet: 0, swarm: 18 }]);
		expect(planSummary(P, plans, colony)).toContain('18 EDP to the swarm');
		expect([swarmDone(colony.swarm_offer, 17), swarmDone(colony.swarm_offer, 18), swarmDone(colony.swarm_offer, 78)]).toEqual([0, 1, 3]);
	});
	it('is told in words', () => {
		const w = new Words({ turn: 5, me: { id: 'p1', entry: [0, 0], techs: [] }, players: [{ id: 'p2', side_name: 'Alp' }], fleets: [] });
		const say = (e: Record<string, unknown>) => w.reportLines([{ star: 'Vega', planet: 0, ...e } as never])[0];
		expect(say({ type: 'swarm', paid: 9, put: 21, new: 0, pieces: 1 })).toBe("9 EDP put into the swarm of 'Vega' planet 1 (21 toward the next part).");
		expect(say({ type: 'swarm', paid: 9, put: 0, new: 1, pieces: 2 })).toBe("9 EDP put into the swarm of 'Vega' planet 1: 2 of 3 parts of a swarm now.");
		expect(say({ type: 'swarm_broken', why: 'siege', owner: 'p2', left: 1 })).toBe("The attack broke a part of the swarm at 'Vega' planet 1 (Alp); 1 left.");
		expect(say({ type: 'swarm_broken', why: 'flare', owner: 'p1', left: 0 })).toBe("The flare broke a part of the swarm at 'Vega' planet 1; 0 left.");
		expect(say({ type: 'star_dimmed' })).toBe("The star 'Vega' has gone dim: a complete swarm surrounds it.");
		expect(say({ type: 'swarm_cut', by: 'p1', owner: 'p2', destroyed: 2, left: 1 })).toBe("Your ships cut down 2 parts of the swarm at 'Vega' planet 1; 1 left.");
		expect(say({ type: 'swarm_cut', by: 'p2', owner: 'p1', destroyed: 1, left: 0 })).toBe("Ships of Alp cut down 1 part of the swarm at 'Vega' planet 1; 0 left.");
		expect(say({ type: 'swarm_cut_failed', reason: 'x' })).toBe("Cutting down the swarm at 'Vega' planet 1 did not happen: x.");
		expect([devices({ swarm: 3 }), devices({ swarm: 1 })]).toEqual([', a complete swarm', ', 1 of 3 parts of a swarm']);
	});
	it('an order to cut one down is saved and read again', () => {
		const g = { id: 'g1', call: vi.fn(async () => ({ ok: true })), refreshView: vi.fn(async () => {}) } as unknown as Game, o = new Orders(g, 0);
		o.setCount('cut', 'Vega#0', 2);
		const sent = [{ type: 'cut_swarm', star: 'Vega', planet: 0, count: 2 }];
		expect(o.list()).toEqual(sent);
		const again = new Orders(g, 0);
		again.sync({ turn: 1, pending: sent });
		expect(again.cut).toEqual({ 'Vega#0': 2 });
		o.stop(); again.stop();
	});
});
