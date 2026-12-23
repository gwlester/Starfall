import { describe, expect, it } from 'vitest';
import { NO_FILTER, applyFilter, choices, filtering, openSeatsOf, paceOf } from './gamefilter';

const seat = (kind: string, user?: string) => ({ kind, user });
const games = [
	{ id: 'a', name: 'Alpha', creator: 'ann', created: 100, status: 'lobby', settings: { deadline_days: 3 },
		seats: [seat('open', 'ann'), seat('open'), seat('open'), seat('ai')], map: { name: 'Original map' } },
	{ id: 'b', name: 'Quick real-time game for 2', creator: 'starfall', created: 300, status: 'lobby',
		settings: { deadline_minutes: 5 }, seats: [seat('open'), seat('open')], map: { name: 'Hyades' } },
	{ id: 'c', name: 'Test', creator: 'bob', created: 200, status: 'finished', settings: {},
		seats: [seat('open', 'bob'), seat('invite'), seat('ai')] }
];
const ids = (xs: { id: string }[]) => xs.map((g) => g.id);

describe('game filters', () => {
	it('reads pace and open seats', () => {
		expect(games.map(paceOf)).toEqual(['days', 'realtime', 'none']);
		expect(games.map(openSeatsOf)).toEqual([2, 2, 0]);            // an invitation seat is not open
	});
	it('sorts by creation date, newest first by default', () => {
		expect(ids(applyFilter(games, NO_FILTER))).toEqual(['b', 'c', 'a']);
		expect(ids(applyFilter(games, { ...NO_FILTER, sort: 'oldest' }))).toEqual(['a', 'c', 'b']);
	});
	it('sorts by name, creator, start and last turn', () => {
		const g2 = games.map((g, i) => ({ ...g, my_move: i === 2, started: [0, 50, 10][i], last_turn_at: [0, 60, 90][i] }));
		const s = (sort: string) => ids(applyFilter(g2, { ...NO_FILTER, sort: sort as never }));
		expect(s('name')).toEqual(['a', 'b', 'c']);
		expect(s('creator')).toEqual(['a', 'c', 'b']);
		expect(s('started')).toEqual(['b', 'c', 'a']);                  // not started: last
		expect(s('last_turn')).toEqual(['c', 'b', 'a']);
		expect(ids(applyFilter(g2, { ...NO_FILTER, waiting: true }))).toEqual(['c']);
		expect(filtering({ ...NO_FILTER, waiting: true })).toBe(true);
	});
	it('filters by each field, and together', () => {
		const f = (x: object) => ids(applyFilter(games, { ...NO_FILTER, ...x }));
		expect(f({ pace: 'realtime' })).toEqual(['b']);
		expect(f({ pace: 'days' })).toEqual(['a']);
		expect(f({ creator: 'bob' })).toEqual(['c']);
		expect(f({ seats: 2 })).toEqual(['b']);
		expect(f({ openSeats: 2 })).toEqual(['b', 'a']);
		expect(f({ map: 'Original map' })).toEqual(['c', 'a']);       // no map: the original
		expect(f({ status: 'finished' })).toEqual(['c']);
		expect(f({ text: 'QUICK' })).toEqual(['b']);
		expect(f({ pace: 'days', creator: 'bob' })).toEqual([]);
	});
	it('offers only values that some game has', () => {
		const c = choices(games);
		expect(c.creators).toEqual(['ann', 'bob', 'starfall']);
		expect(c.seats).toEqual([2, 3, 4]);
		expect(c.maxOpen).toBe(2);
		expect(c.maps).toEqual(['Hyades', 'Original map']);
		expect(filtering(NO_FILTER)).toBe(false);
		expect(filtering({ ...NO_FILTER, sort: 'oldest' })).toBe(false);
		expect(filtering({ ...NO_FILTER, seats: 4 })).toBe(true);
	});
});
