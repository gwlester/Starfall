import { describe, expect, it } from 'vitest';
import { rng } from './maps/mapgen.ts';
import { planQuickGames } from './quick.ts';

const MAPS = [
	{ id: 'original', name: 'Original', max_players: 4 },
	{ id: 'real-forty', name: 'Forty', max_players: 8 },
	{ id: 'mine', name: 'Private', max_players: 8, private: true }
];

describe('quick games', () => {
	it('picks 2 to 8 players and a public map that seats them, or makes one', () => {
		const r = rng('quick');
		const plan = planQuickGames(10, MAPS, undefined, () => r.random());
		expect(plan).toHaveLength(10);
		for (const g of plan) {
			expect(g.players).toBeGreaterThanOrEqual(2);
			expect(g.players).toBeLessThanOrEqual(8);
			expect(g.map_id).not.toBe('mine');
			if (g.map_id) expect(MAPS.find((m) => m.id === g.map_id)!.max_players).toBeGreaterThanOrEqual(g.players!);
			else expect(g.random_map!.max_players).toBe(g.players);
		}
	});
	it('makes a map when none fits', () => {
		const plan = planQuickGames(3, [], undefined, () => 0.99);
		expect(plan.every((g) => g.random_map && g.players === 8)).toBe(true);
	});
});

describe('solo quick games', () => {
	it('give every game one player and the AIs asked for, on maps that seat them all', () => {
		const maps = [{ id: 'small', name: 'Small', max_players: 4 }, { id: 'big', name: 'Big', max_players: 10 }];
		const plan = planQuickGames(20, maps, undefined, () => 0.5, { ais: 5, level: 'aggressive' });
		for (const g of plan) {
			expect(g.ais).toBe(5);
			expect(g.ai_level).toBe('aggressive');
			expect(g.players).toBeUndefined();
			expect(g.map_id ?? 'generated').not.toBe('small');            // 6 players do not fit a 4-entry map
		}
	});
});
