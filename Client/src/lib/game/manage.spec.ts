import { describe, expect, it } from 'vitest';
import { moveShips, reorgOrders, type Column, fillUp, loadOrders, renames, roomFor } from './manage.ts';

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

describe('naming fleets', () => {
	const col = (id: string | null, name: string, was = name, now = 2, orig = 2): Column => ({ id, name, was, orig: { scout: orig }, ships: { scout: now } });
	const go = (cols: Column[], others: string[] = []) => renames(cols, reorgOrders(cols, ids()), others);
	it('nothing changed: nothing to do', () => {
		expect(go([col('a', 'A'), col('b', 'B')], ['C'])).toEqual({ aside: [], after: [] });
	});
	it('a new name, tidied; another case of the same name is a change too', () => {
		expect(go([col('a', '  Home   guard ', 'A'), col('b', 'b', 'B')]).after).toEqual([{ fleet_id: 'a', name: 'Home guard' }, { fleet_id: 'b', name: 'b' }]);
	});
	it('refuses names that are empty, too long or taken', () => {
		expect(go([col('a', ' ', 'A')]).bad).toContain('1 to 30');
		expect(go([col('a', 'x'.repeat(31), 'A')]).bad).toContain('1 to 30');
		expect(go([col('a', 'far', 'A')], ['Far']).bad).toBe("You already have a fleet called 'far'.");
		expect(go([col('a', 'B', 'A'), col('b', 'B')]).bad).toContain("called 'B'");
		expect(go([col('a', '', 'A', 0, 0), col(null, '', '', 2, 0), col(null, '', '', 2, 0)]).bad).toBeUndefined();      // an emptied one goes, new ones get a name
	});
	it('two fleets swap their names', () => {
		expect(go([col('a', 'B', 'A'), col('b', 'A', 'B')], ['Moving 1'])).toEqual({ aside: [{ fleet_id: 'a', name: 'Moving 2' }, { fleet_id: 'b', name: 'Moving 3' }],
			after: [{ fleet_id: 'a', name: 'B' }, { fleet_id: 'b', name: 'A' }] });
	});
	it('a new fleet takes the old name of one that stays, and a merged one brings its name along', () => {
		expect(go([col('a', 'Rest', 'A', 1, 2), col(null, 'A', '', 1, 0)])).toEqual({ aside: [{ fleet_id: 'a', name: 'Moving 1' }], after: [{ fleet_id: 'a', name: 'Rest' }] });
		const joined = [col('a', 'New', 'A', 3, 2), col('b', 'B', 'B', 1, 2)];
		expect(go(joined)).toEqual({ aside: [], after: [] });
		expect(reorgOrders(joined, ids()).at(-1)).toMatchObject({ type: 'merge', name: 'New' });
	});
});

describe('filling carriers', () => {
	const col = (id: string, ships: Record<string, number>) => ({ id, name: id, orig: { ...ships }, ships: { ...ships } });
	const cols = [col('deck', { carrier_1: 1, patrol_boat: 4 }), col('many', { patrol_boat: 9 }), col('few', { patrol_boat: 3, corvette: 1 }), col('none', { cruiser: 1 })];
	it('asks only when more boats of that fleet would fit', () => {
		expect(fillUp(cols, 1, 'patrol_boat', 0, 1)).toBe(6);
		expect(fillUp(cols, 2, 'patrol_boat', 0, 1)).toBe(3);                     // all there are
		expect(fillUp(cols, 1, 'patrol_boat', 0, 6)).toBe(0);
		expect(fillUp(cols, 1, 'patrol_boat', 0, 99)).toBe(0);
		expect(fillUp(cols, 2, 'patrol_boat', 0, 3)).toBe(0);
		expect(fillUp(cols, 1, 'patrol_boat', 3, 1)).toBe(0);
		expect(fillUp(cols, 1, 'patrol_boat', 'new', 1)).toBe(0);
		expect(fillUp(cols, 1, 'patrol_boat', 1, 1)).toBe(0);
		expect(fillUp(cols, 2, 'corvette', 0, 1)).toBe(0);
		expect(fillUp([col('deck', { carrier_1: 1, patrol_boat: 10 }), cols[1]], 1, 'patrol_boat', 0, 1)).toBe(0);
	});
	const f = (id: string, ships: Record<string, number>, more = {}) => ({ id, name: id, at: 'Vega', ships, ...more });
	it('counts boats at the same star that no other carrier has', () => {
		const deck = f('deck', { carrier_1: 1, patrol_boat: 4 }), rest = [f('a', { patrol_boat: 3 }), f('b', { carrier_1: 1, patrol_boat: 10 }), f('c', { carrier_1: 1, patrol_boat: 12 }), f('d', { patrol_boat: 5 }, { at: 'Mira' }), f('e', { patrol_boat: 5 }, { phantom: true })];
		expect(roomFor(deck, [deck, ...rest])).toEqual({ room: 6, spare: 5, aboard: 4 });
		expect(roomFor(deck, [deck, rest[1]])).toBeNull();
		expect(roomFor(f('x', { cruiser: 1 }), rest)).toBeNull();
		expect(roomFor(f('x', { carrier_1: 1, patrol_boat: 10 }), rest)).toBeNull();
		expect(roomFor(f('x', { carrier_1: 1 }, { at: null }), rest)).toBeNull();
		expect(roomFor(undefined, rest)).toBeNull();
	});
	it('puts them aboard, as many as fit', () => {
		const deck = f('deck', { carrier_1: 1, patrol_boat: 4 }), a = f('a', { patrol_boat: 3 }), b = f('b', { patrol_boat: 8 });
		let n = 0;
		expect(loadOrders(deck, [a, deck, b], () => 'n' + ++n)).toEqual([
			{ type: 'split', fleet_id: 'b', ships: { patrol_boat: 3 }, new_id: 'n1', name: null },
			{ type: 'merge', fleet_ids: ['deck', 'a', 'n1'], new_id: 'n2', name: 'deck' }]);
	});
});
