import { describe, expect, it } from 'vitest';
import { moveShips, reorgOrders, type Column } from './manage.ts';

const ids = () => { let n = 0; return () => 'n' + ++n; };

describe('reorganizing fleets', () => {
	const two: Column[] = [
		{ id: 'a', name: 'A', orig: { scout: 4, corvette: 2 }, ships: { scout: 4, corvette: 2 } },
		{ id: 'b', name: 'B', orig: { transport: 10 }, ships: { transport: 10 } }
	];
	it('nothing moved: no orders', () => {
		expect(reorgOrders(two, ids())).toEqual([]);
	});
	it('ships moved into a new fleet: one split, named', () => {
		const c = moveShips(two, 1, 'transport', 'new', 5);
		c[2].name = 'Settlers';
		expect(reorgOrders(c, ids())).toEqual([{ type: 'split', fleet_id: 'b', ships: { transport: 5 }, new_id: 'n1', name: 'Settlers' }]);
	});
	it('some ships onto another fleet: split then merge', () => {
		const c = moveShips(two, 0, 'scout', 1, 2);
		const o = reorgOrders(c, ids());
		expect(o[0]).toMatchObject({ type: 'split', fleet_id: 'a', ships: { scout: 2 } });
		expect(o[1]).toMatchObject({ type: 'merge', fleet_ids: ['b', o[0].new_id] });
	});
	it('a fleet emptied into another: a plain merge', () => {
		let c = moveShips(two, 0, 'scout', 1, 4);
		c = moveShips(c, 0, 'corvette', 1, 2);
		const o = reorgOrders(c, ids());
		expect(o).toHaveLength(1);
		expect(o[0]).toMatchObject({ type: 'merge', fleet_ids: ['b', 'a'] });
	});
	it('moving never takes more than there is, and empty new columns go away', () => {
		const c = moveShips(two, 0, 'corvette', 'new', 9);
		expect(c[0].ships.corvette).toBe(0);
		expect(c[2].ships.corvette).toBe(2);
		expect(moveShips(c, 2, 'corvette', 0, 2)).toHaveLength(2);
		expect(moveShips(two, 0, 'scout', 0, 1)).toBe(two);
	});
});
