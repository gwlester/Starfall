import { describe, expect, it } from 'vitest';
import { Words, coord, placeDest, planetText, shipsText, shipCount } from './text.ts';

const view = {
	turn: 5,
	me: { id: 'p1', entry: [13, -9.5] },
	players: [{ id: 'p1', side_name: 'Bwbach' }, { id: 'p2', side_name: 'Alp' }],
	fleets: [{ id: 'p1-f1', name: 'Scouts', mine: true }],
	result: null
};
const w = new Words(view);

describe('words', () => {
	it('names places, ships and planets', () => {
		expect(coord([-4.33, 7.5])).toBe('(\u22124.3, 7.5)');
		expect(placeDest('Vega')).toBe("'Vega'");
		expect(placeDest([1, 2])).toBe('(1.0, 2.0)');
		expect(placeDest(null)).toBe('?');
		expect(shipsText({ transport_cet: 2, patrol_boat: 1 })).toBe('2 transport, 1 patrol boat');
		expect(shipCount({ scout: 4, corvette: 2 })).toBe(6);
		expect(planetText({ type: 'sub_terran', capacity: 40, bonus: 10, mineral_rich: true })).toBe('sub-terran, up to 40 million (+10 for you), mineral-rich');
		expect(planetText({ type: 'barren', capacity: 10, settle_as: null })).toContain('you cannot settle it');
	});
	it('names sides and fleets', () => {
		expect(w.sideName('p2')).toBe('Alp');
		expect(w.sideName('neutral')).toBe('Neutral');
		expect(w.sideName('p9')).toBe('p9');
		expect(w.fleetName('p1-f1')).toBe('Scouts');
		expect(w.fleetStatus({ name: 'A', pos: null })).toBe("Fleet 'A' waiting to enter at (13.0, \u22129.5)");
		expect(w.fleetStatus({ name: 'A', pos: [1, 1], at: 'Vega', destination: 'Mira' })).toBe("Fleet 'A' at 'Vega' heading for 'Mira'");
		expect(w.fleetStatus({ name: 'A', pos: [1, 1], at: null, route: [[2, 2]] })).toBe("Fleet 'A' at (1.0, 1.0) in transit to (2.0, 2.0)");
	});
	it('says when a colony produces', () => {
		expect(w.prodTag({ next_production: null }).text).toBe('no more production');
		expect(w.prodTag({ next_production: 5, due_now: true }).due).toBe(true);
		expect(w.prodTag({ next_production: 8, founded_turn: 4 }).text).toContain('in 4 turns');
	});
	it('turns events into sentences, moves first', () => {
		const lines = w.reportLines([
			{ type: 'explored', star: 'Vega', planets: [{ type: 'terran', capacity: 60 }] },
			{ type: 'move', fleet: 'f1', name: 'Scouts', at: 'Mira' },
			{ type: 'move', fleet: 'f2', name: 'Big', at: 'Vega' },
			{ type: 'arrived', fleet: 'f2', name: 'Big', star: 'Vega' },
			{ type: 'battle', star: 'Vega', rounds: [{ destroyed: { p2: { scout: 2 } } }, { destroyed: { p2: { scout: 1 } } }], withdrew: [] },
			{ type: 'research', tech: 'speed_3', paid: 15, cost: 15, acquired: true },
			{ type: 'disaster', kind: 'meteor', star: 'Vega', planet: 0, owner: 'p2', killed: 3, factories: 1 },
			{ type: 'nonsense' }
		]);
		expect(lines[0]).toBe("Fleet 'Scouts' moved to 'Mira'.");
		expect(lines).toContain("Fleet 'Big' arrived at 'Vega'.");
		expect(lines).toContain("Explored 'Vega': terran, up to 60 million.");
		expect(lines).toContain("Battle at 'Vega': 2 round(s). Alp lost 3 scout.");
		expect(lines).toContain('Research speed 3: 15/15 IP - acquired!');
		expect(lines).toContain("Meteor impact at 'Vega' planet 1 (Alp): 3 million died, 1 factories destroyed.");
		expect(lines).toHaveLength(6);
	});
});
