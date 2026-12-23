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
			if (g.map_id) expect(MAPS.find((m) => m.id === g.map_id)!.max_players).toBeGreaterThanOrEqual(g.players);
			else expect(g.random_map!.max_players).toBe(g.players);
		}
	});
	it('makes a map when none fits', () => {
		const plan = planQuickGames(3, [], undefined, () => 0.99);
		expect(plan.every((g) => g.random_map && g.players === 8)).toBe(true);
	});
});
