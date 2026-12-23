import { describe, expect, it } from 'vitest';
import { factoryCost, factoryLimit, openingCost, planSummary, plansFrom, shipCost, spend, techsAfter, toOrder } from './production.ts';

const P = {
	techs: ['industrial_technology'],
	costs: { ships: { scout: { cost: 3, pair: 5 }, corvette: { cost: 8, pair: null } }, installations: { factory: 4, missile_base: 4 } },
	colonies: [
		{ star: 'Alcor', planet: 0, ip: 30, bonus_limit: 2, techs: [], research: [{ id: 'robotic_industry', cost: 20, paid: 5 }] },
		{ star: 'Vega', planet: 1, ip: 40, bonus_limit: 10, techs: [], research: [] }
	],
	order: [{ star: 'Vega', planet: 1, ships: { scout: 3 }, installations: { factory: 2 } }]
};

describe('production', () => {
	it('prices ships in pairs where the rules say so', () => {
		expect(shipCost(P, 'scout', 3)).toBe(8);
		expect(shipCost(P, 'corvette', 3)).toBe(24);
	});
	it('starts from the plan the server holds', () => {
		const pl = plansFrom(P);
		expect(pl['Alcor#0']).toEqual({ emigrate: 0, ships: {}, installations: {}, research: {} });
		expect(pl['Vega#1'].ships).toEqual({ scout: 3 });
		expect(spend(P, pl, P.colonies[1]).total).toBe(8 + 8);
	});
	it('counts emigrants and their bonus, capped', () => {
		const pl = plansFrom(P);
		pl['Alcor#0'].emigrate = 9; // 3 bonus, capped at 2
		expect(spend(P, pl, P.colonies[0])).toEqual({ total: 11, transports: 11, bonus: 2 });
	});
	it('a tech one colony finishes counts for it and the colonies after it', () => {
		const pl = plansFrom(P);
		pl['Alcor#0'].research = { robotic_industry: 15 };
		expect(techsAfter(P, pl).has('robotic_industry')).toBe(true);
		expect(spend(P, pl, P.colonies[1]).total).toBe(8 + 2 * 3); // factories now cost 3
		pl['Alcor#0'].research = { robotic_industry: 14 };
		expect(techsAfter(P, pl).has('robotic_industry')).toBe(false);
	});
	it('limits factories by technology', () => {
		expect(factoryLimit(new Set(), 10)).toBe(0);
		expect(factoryLimit(new Set(['industrial_technology']), 10)).toBe(10);
		expect(factoryLimit(new Set(['industrial_technology', 'improved_industrial_technology']), 10)).toBe(20);
		expect(factoryLimit(new Set(['robotic_industry']), 10)).toBeNull();
		expect(factoryCost(new Set(['robotic_industry']))).toBe(3);
	});
	it('sends only what is bought, and sums it up', () => {
		const pl = plansFrom(P);
		pl['Vega#1'].installations.missile_base = 0;
		expect(toOrder(P, pl)).toEqual([{ star: 'Alcor', planet: 0 }, { star: 'Vega', planet: 1, ships: { scout: 3 }, installations: { factory: 2 } }]);
		expect(planSummary(P, pl, P.colonies[1])).toBe('Vega 2: 3 scout, 2 factory (16 of 40 IP)');
		expect(planSummary(P, pl, P.colonies[0])).toBe('Alcor 1: nothing (0 of 30 IP)');
	});
	it('prices the opening purchase', () => {
		expect(openingCost(3, 1, { speed_3: 5 })).toBe(5 + 3 + 8 + 5);
	});
});
