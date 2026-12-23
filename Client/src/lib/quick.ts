// Quick games (R44-4): the admin's browser picks each game's players and map; the server makes the games.
import * as mapgen from './maps/mapgen.ts';
import type { StarOdds } from './maps/mapgen.ts';

export type MapChoice = { id: string; name: string; max_players: number; private?: boolean };
export type QuickGame = { players: number; map_id?: string; random_map?: mapgen.StarMap; label: string };

export const QUICK_MAX = 10;
export const PLAYERS: [number, number] = [2, 8];
/** How often a game gets a map made for it rather than an existing one. */
export const GENERATED_SHARE = 0.3;

/** `count` games of 2 to 8 players, each on a random public map that seats them, or a generated one. */
export function planQuickGames(count: number, maps: MapChoice[], odds?: StarOdds, rnd: () => number = Math.random): QuickGame[] {
	const out: QuickGame[] = [];
	for (let i = 0; i < count; i++) {
		const n = PLAYERS[0] + Math.floor(rnd() * (PLAYERS[1] - PLAYERS[0] + 1));
		const fit = maps.filter((m) => !m.private && m.max_players >= n);
		if (!fit.length || rnd() < GENERATED_SHARE) {
			const stars = Math.min(mapgen.MAX_STARS, Math.max(mapgen.MIN_STARS, Math.round(n * (12 + rnd() * 8))));
			out.push({ players: n, random_map: mapgen.generate(stars, n, rnd(), { odds }), label: `generated map, ${stars} stars` });
		} else {
			const m = fit[Math.floor(rnd() * fit.length)];
			out.push({ players: n, map_id: m.id, label: m.name });
		}
	}
	return out;
}
