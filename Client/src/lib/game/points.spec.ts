import { describe, expect, it, vi } from 'vitest';
import type { Game } from './game.svelte.ts';
import { Orders } from './orders.svelte.ts';
import { Words, damageLines, standingSummary } from './text.ts';

describe('battles by points', () => {
	const w = new Words({ turn: 5, me: { id: 'p1', entry: [0, 0], techs: [] }, players: [{ id: 'p2', side_name: 'Alp' }], fleets: [] });
	const say = (e: Record<string, unknown>) => w.reportLines([{ type: 'battle', star: 'Vega', withdrew: [], ...e } as never]);
	it('tells the damage, round by round, and lucky hits', () => {
		const lines = say({ rounds: [{ round: 1, destroyed: {}, damage: { p1: 1, p2: 12 } }, { round: 2, destroyed: { p2: { cruiser: 1 } }, damage: { p2: 3 }, lucky: { p2: { cruiser: 1 } } }, { round: 3, destroyed: {} }] });
		expect(lines).toHaveLength(4);
		expect(lines[0]).toContain('3 round(s). Alp lost 1 cruiser');
		expect(lines[0]).toContain('Alp took 15 points of damage');
		expect(lines[0]).toContain('A lucky hit destroyed 1 cruiser of Alp.');
		expect(lines[1]).toMatch(/^· Round 1: .* 1 point; Alp 12 points\.$/);
		expect(lines[2]).toBe('· Round 2: Alp 3 points, lost 1 cruiser.');
		expect(lines[3]).toBe('· Round 3: nobody was hurt.');
	});
	it('tells older battles as before', () => {
		expect(say({ rounds: [{ round: 1, destroyed: { p2: { cruiser: 1 } } }] })).toEqual(["Battle at 'Vega': 1 round(s). Alp lost 1 cruiser."]);
	});
	it('names damaged ships and the orders', () => {
		expect(damageLines({ cruiser: [{ offense: 6, defense: 2, left: 8, full: 13 }], carrier_1: [{ offense: 0, defense: 3, left: 9, full: 13 }] })).toEqual(['cruiser: 8 of 13 points left (6 offense, 2 defense)', 'carrier I: 9 of 13 points left (0 offense, 3 defense)']);
		expect(damageLines(undefined)).toEqual([]);
		expect(standingSummary({ targeting: 'strongest', offense: 'divide', defense: 'even' })).toBe('aim at their strongest ships; divide fire evenly over all; defense: divided evenly among those who fire');
	});
	it('the orders are saved and read again', () => {
		const g = { id: 'g1', call: vi.fn(async () => ({ ok: true })), refreshView: vi.fn(async () => {}) } as unknown as Game, o = new Orders(g, 0);
		const sent = [{ type: 'standing', offense: 'concentrate', defense: 'strongest' }];
		o.sync({ turn: 1, pending: sent });
		expect(o.standing).toMatchObject({ offense: 'concentrate', defense: 'strongest' });
	});
});
