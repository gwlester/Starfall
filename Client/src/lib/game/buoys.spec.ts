import { describe, expect, it } from 'vitest';
import { along, thisTurn, type Pt } from './geo.ts';
import { hardwareText, plansFrom, planSummary, spend, toOrder } from './production.ts';
import { inGame, TOPICS } from '../help/topics.ts';

const c = { star: 'Vega', planet: 0, ip: 20, population_after_growth: 9, bonus_limit: 0, research: [], buoy_offer: { cost: 1 }, watch_offer: { now: 2 } };
const P = { techs: [], colonies: [c], costs: { ships: {}, installations: {} }, order: [{ star: 'Vega', planet: 0, buoys: 3, watch: 4 }] };

describe('sensor buoys and counter-intelligence', () => {
	it('are paid for, saved and told', () => {
		const plans = plansFrom(P), o = plans['Vega#0'];
		expect(spend(P, plans, c)).toMatchObject({ total: 7, hardware: 3, people: 4 });
		expect(toOrder(P, plans)).toEqual(P.order);
		expect(hardwareText(o)).toBe('3 sensor buoys');
		expect(planSummary(P, plans, c)).toBe('Vega planet 1: 3 sensor buoys, 4 EDP to counter-intelligence (7 of 20 EDP)');
	});
	it('are left on the way of this turn', () => {
		const from: Pt = [0, 0], route: Pt[] = [[3, 0], [3, 10]];
		expect(thisTurn(from, route, [[3, 1], [3, 10]])).toEqual([[0, 0], [3, 0], [3, 1]]);
		expect(thisTurn(from, route, [[2, 0]])).toEqual([[0, 0], [2, 0]]);
		expect(thisTurn(from, [], [])).toEqual([[0, 0]]);
		const way = thisTurn(from, route, [[3, 1]]);
		expect([0, 50, 100].map((n) => along(way, n))).toEqual([[0, 0], [2, 0], [3, 1]]);
		expect(along([[4, 4]], 100)).toEqual([4, 4]);
	});
	it('have help only where they are in the game', () => {
		for (const [id, rule] of [['buoys', 'V_sensor_buoys'], ['resistance', 'W_resistance']]) {
			const t = TOPICS.find((x) => x.id === id)!;
			expect([inGame(t, { optional_rules: [rule] }), inGame(t, { optional_rules: [] })]).toEqual([true, false]);
		}
	});
});
