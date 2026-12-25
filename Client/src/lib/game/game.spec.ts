import { describe, expect, it } from 'vitest';
import { byTurn } from './game.svelte.ts';

describe('the engine\'s report', () => {
	it('has one entry for each turn, the latest first', () => {
		const given = [{ turn: 1, events: ['a'] }, { turn: 1, events: ['b'] }, { turn: 2, events: [] }, { turn: 3, events: ['c'] }];
		expect(byTurn(given)).toEqual([{ turn: 3, events: ['c'] }, { turn: 2, events: [] }, { turn: 1, events: ['a', 'b'] }]);
		expect(given[0].events).toEqual(['a']);
		expect(byTurn([])).toEqual([]);
	});
});
