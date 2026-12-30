import { describe, expect, it } from 'vitest';
import { earning, hardwareText, idle, idleText, keepPlans, keptPlans, ckey, factoryCost, factoryLimit, most, mostAt, openingCost, planSummary, plansFrom, shipCost, spend, techsAfter, toGo, toOrder, worksTurns } from './production.ts';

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
	it('keeps a plan that is not submitted, for this turn and until something else is submitted', () => {
		const Q = { ...P, production_turn: 4 }, pl = plansFrom(Q);
		expect(keepPlans(Q, pl)).toBe(null);                                      // just what the server has
		pl['Vega#1'].ships = { corvette: 0, scout: 3 };
		expect(keepPlans(Q, pl)).toBe(null);
		pl['Alcor#0'].research = { robotic_industry: 7 };
		const text = keepPlans(Q, pl)!;
		expect(toOrder(Q, keptPlans(Q, text)!)).toEqual(toOrder(Q, pl));
		expect(keptPlans({ ...Q, production_turn: 8 }, text)).toBe(null);
		expect(keptPlans({ ...Q, order: [] }, text)).toBe(null);
		expect([keptPlans(Q, null), keptPlans(Q, 'nonsense')]).toEqual([null, null]);
	});
	it('says what is bought, and which colonies have nothing to spend', () => {
		const pl = plansFrom(P), poor = { ...P.colonies[0], ip: 0, pays_ip: false, population_after_growth: 130, collapse: { at: 120, to: 3 }, mask_offer: { now: 'weak', cost: 3, kinds: ['weak'] } };
		expect(hardwareText(pl['Vega#1'])).toBe('3 scouts, 2 factories');
		expect(hardwareText({ ...pl['Vega#1'], ships: { patrol_boat: 1 }, installations: { climate_control: 2 } })).toBe('1 patrol boat, 2 climate control');
		expect(spend(P, pl, P.colonies[1])).toMatchObject({ hardware: 16, research: 0, people: 0 });
		const Q = { ...P, colonies: [poor, P.colonies[1]] };
		expect([earning(Q).length, idle(Q).map(idleText)]).toEqual([1, ['Alcor 1 (recently conquered, will collapse, its mask falls)']]);
		expect(idleText({ ...poor, pays_ip: true, crowded: 50, collapse: null, mask_offer: null })).toBe('Alcor 1 (overcrowded)');
		expect(idleText({ ...poor, assimilated_in: 3, collapse: null, mask_offer: null })).toBe('Alcor 1 (its people are being won over)');
		expect(spend(Q, plansFrom(Q), poor).total).toBe(0);                       // it cannot pay for the mask, so the server is not told to keep it
		expect(toOrder(Q, plansFrom(Q))[0]).toEqual({ star: 'Alcor', planet: 0 });
	});
	it('counts what goes into terraforming, and says how long it takes', () => {
		const pl = plansFrom({ ...P, order: [{ star: 'Vega', planet: 1, terraform: 10 }] });
		expect(spend(P, pl, P.colonies[1]).total).toBe(10);
		expect(toOrder(P, pl)[1]).toEqual({ star: 'Vega', planet: 1, terraform: 10 });
		expect(planSummary(P, pl, P.colonies[1])).toContain('10 EDP to terraforming (10 of 40 EDP)');
		pl['Alcor#0'].research = { robotic_industry: 12 };
		expect(mostAt(P, pl, P.colonies[0], 40, (o, n) => (o.terraform = n))).toBe(18);
		expect(worksTurns({ put: 0, work: 60 }, 0)).toBe(null);
		expect(worksTurns({ put: 5, work: 45 }, 5)).toBe(5);
	});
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
		expect(spend(P, pl, P.colonies[0])).toEqual({ total: 11, transports: 11, bonus: 2, hardware: 0, research: 0, people: 11 });
	});
	it('a tech one colony finishes counts for it and the colonies after it', () => {
		const pl = plansFrom(P);
		pl['Alcor#0'].research = { robotic_industry: 15 };
		expect(techsAfter(P, pl).has('robotic_industry')).toBe(true);
		expect(spend(P, pl, P.colonies[1]).total).toBe(8 + 2 * 3); // factories now cost 3
		pl['Alcor#0'].research = { robotic_industry: 14 };
		expect(techsAfter(P, pl).has('robotic_industry')).toBe(false);
	});
	it('adds up what colonies pay for a tech where they share research', () => {
		const speed = { id: 'speed_3', cost: 15, paid: 4 }, two = { ...P, order: [], colonies: P.colonies.map((c) => ({ ...c, research: [speed] })) };
		for (const shared_research of [false, true]) {
			const Q = { ...two, shared_research }, pl = plansFrom(Q);
			pl['Alcor#0'].research = { speed_3: 5 };
			pl['Vega#1'].research = { speed_3: 6 };
			expect(techsAfter(Q, pl).has('speed_3')).toBe(shared_research);
			expect(techsAfter(Q, pl, 'Alcor#0').has('speed_3')).toBe(false);      // not before the second has paid
			expect(toGo(Q, pl, Q.colonies[1], speed)).toBe(shared_research ? 6 : 11);
			pl['Alcor#0'].research = { speed_3: 30 };
			expect(toGo(Q, pl, Q.colonies[1], speed)).toBe(shared_research ? 0 : 11);
		}
	});
	it('says how much of a thing can still be paid for', () => {
		expect(most(25, 100, (n) => openingCost(n, 0, {}))).toBe(10);                // 5 pairs
		expect(most(24, 100, (n) => openingCost(n, 0, {}))).toBe(9);
		expect(most(25, 4, (n) => n)).toBe(4);
		expect(most(0, 9, (n) => n)).toBe(0);
		expect(most(5, -3, (n) => n)).toBe(0);
		const pl = plansFrom(P), [alcor, vega] = P.colonies;                         // Vega: 40, with 3 scouts and 2 factories for 16
		expect(mostAt(P, pl, vega, Infinity, (o, n) => (o.ships.corvette = n))).toBe(3);
		expect(mostAt(P, pl, vega, Infinity, (o, n) => (o.ships.scout = n))).toBe(12);  // instead of the three: 32 left
		expect(mostAt(P, pl, alcor, 15, (o, n) => (o.research = { robotic_industry: n }))).toBe(15);
		expect(mostAt(P, pl, { ...alcor, ip: 1 }, 15, (o, n) => (o.research = { robotic_industry: n }))).toBe(1);
		expect(pl).toEqual(plansFrom(P));                                            // only asked, not changed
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
		expect(planSummary(P, pl, P.colonies[1])).toBe('Vega planet 2: 3 scout, 2 factory (16 of 40 EDP)');
		expect(planSummary(P, pl, P.colonies[0])).toBe('Alcor planet 1: nothing (0 of 30 EDP)');
	});
	it('fills bigger transports, as soon as the research is paid', () => {
		const pl = plansFrom(P), c = { ...P.colonies[0], ip: 10, bonus_limit: 5, research: [{ id: 'life_support_3', cost: 5, paid: 0 }] };
		const Q = { ...P, techs: ['life_support_2'], colonies: [c] }, o = pl[ckey(c)];
		Object.assign(o, { emigrate: 9, ships: {}, installations: {}, research: {} });
		expect(spend(Q, pl, c)).toMatchObject({ total: 6, transports: 6, bonus: 3 });
		o.research = { life_support_3: 5 };
		expect(spend(Q, pl, c)).toMatchObject({ total: 8, transports: 3, bonus: 3 });
		o.research = {};
		expect(mostAt(Q, pl, c, 100, (x, n) => (x.emigrate = n))).toBe(15);
		expect(mostAt({ ...Q, techs: ['life_support_4'] }, pl, c, 100, (x, n) => (x.emigrate = n))).toBe(75);
	});
	it('sends the delay of a plague project only while it is paid for', () => {
		const pl = plansFrom({ ...P, order: [{ star: 'Alcor', planet: 0, research: { plague_alp: 5 }, delays: { plague_alp: 4 } }] });
		expect(toOrder(P, pl)[0]).toEqual({ star: 'Alcor', planet: 0, research: { plague_alp: 5 }, delays: { plague_alp: 4 } });
		pl['Alcor#0'].research = { speed_3: 5 };
		expect(toOrder(P, pl)[0]).toEqual({ star: 'Alcor', planet: 0, research: { speed_3: 5 } });
	});
	it('prices the opening purchase', () => {
		expect(openingCost(3, 1, { speed_3: 5 })).toBe(5 + 3 + 8 + 5);
	});
});
