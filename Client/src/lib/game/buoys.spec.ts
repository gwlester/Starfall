import { describe, expect, it } from 'vitest';
import { along, thisTurn, type Pt } from './geo.ts';
import { buoyPrice, buoysFor, edpFor, kindText, lineText, loadText, storeAt, takeOut } from './buoys.ts';
import { hardwareText, plansFrom, planSummary, spend, toOrder } from './production.ts';
import { inGame, TOPICS } from '../help/topics.ts';
import { Words } from './text.ts';

const offer = { per: 10, kinds: [{ kind: '2x16', size: 3 }, { kind: '1x8', size: 1 }] }, sizes = { '1x8': 1, '2x8': 2, '1x16': 2, '2x16': 3 };
const c = { star: 'Vega', planet: 0, ip: 20, population_after_growth: 9, bonus_limit: 0, research: [], buoy_offer: offer, watch_offer: { now: 2 } };
const P = { techs: [], colonies: [c], costs: { ships: {}, installations: {} }, order: [{ star: 'Vega', planet: 0, buoys: { '1x8': 12, '2x16': 3 }, watch: 4 }] };

describe('sensor buoys and counter-intelligence', () => {
	it('are paid for, saved and told', () => {
		const plans = plansFrom(P), o = plans['Vega#0'];
		expect([{ '1x8': 1 }, { '1x8': 10 }, { '1x8': 11 }, { '2x16': 3, '1x8': 1 }, {}].map((l: object) => buoyPrice(offer, l as Record<string, number>))).toEqual([1, 1, 2, 1, 0]);
		expect(spend(P, plans, c)).toMatchObject({ total: 7, hardware: 3, people: 4 });
		expect(toOrder(P, plans)).toEqual(P.order);
		expect(hardwareText(o)).toBe('15 sensor buoys');
		expect(planSummary(P, plans, c)).toBe('Vega planet 1: 15 sensor buoys, 4 EDP to counter-intelligence (7 of 20 EDP)');
	});
	it('are bought for whole EDP', () => {
		const buys = (size: number) => [0, 1, 2, 3].map((edp) => buoysFor(offer, { size }, edp));
		expect([1, 2, 3, 4, 5].map(buys)).toEqual([[0, 10, 20, 30], [0, 5, 10, 15], [0, 3, 6, 10], [0, 2, 5, 7], [0, 2, 4, 6]]);
		for (const size of [1, 2, 3, 4, 5]) for (let edp = 0; edp < 40; edp++) {                      // the box shows what was typed, and that is the price
			const n = buoysFor(offer, { size }, edp);
			expect(edpFor(offer, { size }, n)).toBe(edp);
			expect(buoyPrice({ per: 10, kinds: [{ kind: 'k', size }] }, { k: n })).toBe(edp);
		}
	});
	it('are kept in warehouses and left the best first', () => {
		expect(storeAt([{ star: 'Vega', status: 'own', buoys: { '1x8': 3 } }, { star: 'Vega', status: 'held', buoys: { '1x8': 1, '2x8': 2 } }, { star: 'Vega', status: 'conquered', buoys: { '1x8': 9 } }, { star: 'Mira', status: 'own', buoys: { '1x8': 5 } }], 'Vega')).toEqual({ '1x8': 4, '2x8': 2 });
		const load = { '1x8': 2, '2x16': 1 };
		expect(loadText(load, sizes)).toBe('1 (2 units, 16 turns), 2 (1 unit, 8 turns)');
		expect([takeOut(load, sizes, 1, '1x8'), takeOut(load, sizes, 5, null), load]).toEqual([['1x8'], ['2x16', '1x8'], { '1x8': 0, '2x16': 0 }]);
		expect([kindText('1x8'), lineText({ start: 'Vega', to: [1, -2.5], every: 2 })]).toEqual(['1 unit, 8 turns', "from 'Vega' to (1.0, \u22122.5), one every 2 units"]);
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
	it('report in the history, with the owner only when that is known', () => {
		const w = new Words({ me: { id: 'p1' }, players: [{ id: 'p2', side_name: 'Alp' }], fleets: [] }), say = (e: object) => w.reportLines([e as never])[0], way = { type: 'buoy_report', from: [0, 0], to: [2, 0] };
		expect([say({ ...way, fleet_owner: 'p2', ships: { corvette: 3 } }), say({ ...way, ships: { corvette: 3 } }), say({ ...way, ships: {}, cloaked: 2 })]).toEqual([
			'Your sensor buoys saw ships of Alp (3 corvette) fly from (0.0, 0.0) to (2.0, 0.0).', 'Your sensor buoys saw ships of somebody you cannot tell (3 corvette) fly from (0.0, 0.0) to (2.0, 0.0).',
			'Your sensor buoys noticed 2 cloaked ships of somebody you cannot tell fly from (0.0, 0.0) to (2.0, 0.0).']);
		expect(say({ type: 'buoy_silent', at: [[1, 1], [1, 1], [2, 2]] })).toBe('3 sensor buoys of yours have gone silent, at (1.0, 1.0), (2.0, 2.0).');
	});
	it('have help only where they are in the game', () => {
		for (const [id, rule] of [['buoys', 'V_sensor_buoys'], ['resistance', 'W_resistance']]) {
			const t = TOPICS.find((x) => x.id === id)!;
			expect([inGame(t, { optional_rules: [rule] }), inGame(t, { optional_rules: [] })]).toEqual([true, false]);
		}
	});
});
