import { describe, expect, it } from 'vitest';
import { NO_FILTER, activeCount, applyFilter, choices, filtering, keptFilter, lengthOf, makerOf, mapKindOf, openSeatsOf, paceOf } from './gamefilter';

const seat = (kind: string, user?: string) => ({ kind, user });
const games = [
	{ id: 'a', name: 'Alpha', creator: 'ann', created: 100, status: 'lobby', settings: { deadline_days: 3 },
		seats: [seat('open', 'ann'), seat('open'), seat('open'), seat('ai')], map: { name: 'The Frontier' } },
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
		expect(f({ pace: ['realtime'] })).toEqual(['b']);
		expect(f({ pace: ['days'] })).toEqual(['a']);
		expect(f({ creator: ['bob'] })).toEqual(['c']);
		expect(f({ seats: [2] })).toEqual(['b']);
		expect(f({ openSeats: 2 })).toEqual(['b', 'a']);
		expect(f({ map: ['The Frontier'] })).toEqual(['a']);
		expect(f({ map: ['Unknown map'] })).toEqual(['c']);          // it does not say
		expect(f({ status: ['finished'] })).toEqual(['c']);
		expect(f({ text: 'QUICK' })).toEqual(['b']);
		expect(f({ pace: ['days'], creator: ['bob'] })).toEqual([]);
	});
	it('keeps the games that have any of the values ticked in one filter', () => {
		const g3 = [...games, { id: 'd', name: 'D', creator: 'ann', created: 50, status: 'running', settings: {}, seats: [seat('open', 'ann'), seat('open', 'bob')] }];
		const f = (x: object) => ids(applyFilter(g3, { ...NO_FILTER, ...x }));
		expect(f({ status: ['lobby', 'running'] })).toEqual(['b', 'a', 'd']);      // all that are not finished
		expect(f({ status: ['lobby', 'running'], creator: ['ann', 'bob'] })).toEqual(['a', 'd']);
		expect(f({ seats: [3, 4] })).toEqual(['c', 'a']);
		expect(f({ status: ['lobby', 'running', 'finished'] })).toHaveLength(4);
		expect(f({ status: [] })).toHaveLength(4);
		expect(activeCount({ ...NO_FILTER, status: ['lobby', 'running'] })).toBe(1);   // one filter, however many values
	});
	it('reads back a filter that was kept, and leaves out what does not fit', () => {
		const f = { ...NO_FILTER, status: ['lobby', 'running'], seats: [2, 4], openSeats: 3, text: 'x', waiting: true, sort: 'name' as const };
		expect(keptFilter(JSON.parse(JSON.stringify(f)))).toEqual(f);
		for (const odd of [null, undefined, 'x', 3, [], { status: 'lobby', seats: ['2'], sort: 'odd', text: 5, other: 1, pace: null }]) expect(keptFilter(odd)).toEqual(NO_FILTER);
		const one = keptFilter({});
		one.status.push('lobby');
		expect(NO_FILTER.status).toEqual([]);                                     // never the shared one
	});
	it('offers only values that some game has', () => {
		const c = choices(games);
		expect(c.creators).toEqual(['ann', 'bob', 'starfall']);
		expect(c.seats).toEqual([2, 3, 4]);
		expect(c.maxOpen).toBe(2);
		expect(c.maps).toEqual(['Hyades', 'The Frontier', 'Unknown map']);
		expect(filtering(NO_FILTER)).toBe(false);
		expect(filtering({ ...NO_FILTER, sort: 'oldest' })).toBe(false);
		expect(filtering({ ...NO_FILTER, seats: [4] })).toBe(true);
	});
	it('reads the kind of map, length and who made the game', () => {
		const m = (id: string) => mapKindOf({ map: { id } });
		expect([m('frontier'), m('real-lmc'), m('random-ab12'), m('my-map-1')]).toEqual(['standard', 'real', 'generated', 'creator']);
		expect([10, 20, 21, 35, 36, null].map((turns) => lengthOf({ settings: { turns } }))).toEqual(['short', 'short', 'medium', 'medium', 'long', 'unlimited']);
		expect([{}, { quick: true }, { quick: true, solo: true }].map(makerOf)).toEqual(['player', 'quick', 'solo']);
	});
	it('filters by scenario, AIs, maker, visibility, length, Capture the Flag and disasters', () => {
		const more = [
			{ id: 'd', name: 'D', created: 1, quick: true, solo: true, visibility: 'public', seats: [seat('open'), seat('ai')],
				settings: { scenario: 'space_gamer_2', turns: 20, capture_the_flag: true, disasters: 'rare' } },
			{ id: 'e', name: 'E', created: 2, visibility: 'invite', seats: [seat('open'), seat('open')],
				settings: { scenario: 'standard', turns: 44, disasters: 'off' } }
		];
		const f = (x: object) => ids(applyFilter(more, { ...NO_FILTER, ...x }));
		expect(f({ scenario: ['space_gamer_2'] })).toEqual(['d']);
		expect(f({ ai: ['with'] })).toEqual(['d']);
		expect(f({ ai: ['without'] })).toEqual(['e']);
		expect(f({ maker: ['quick'] })).toEqual(['d']);                    // quick includes solo
		expect(f({ maker: ['solo'] })).toEqual(['d']);
		expect(f({ maker: ['player'] })).toEqual(['e']);
		expect(f({ visibility: ['invite'] })).toEqual(['e']);
		expect(f({ length: ['long'] })).toEqual(['e']);
		expect(f({ ctf: ['on'] })).toEqual(['d']);
		expect(f({ ctf: ['off'] })).toEqual(['e']);
		expect(f({ disasters: ['on'] })).toEqual(['d']);
		expect(activeCount({ ...NO_FILTER, ctf: ['on'], ai: ['with'], text: ' ' })).toBe(2);
	});
	it('sorts by time left, games without a time limit last', () => {
		const g = [{ id: 'x', created: 1 }, { id: 'y', created: 2, deadline: 500 }, { id: 'z', created: 3, deadline: 100 }];
		expect(ids(applyFilter(g, { ...NO_FILTER, sort: 'time_left' }))).toEqual(['z', 'y', 'x']);
	});
});
