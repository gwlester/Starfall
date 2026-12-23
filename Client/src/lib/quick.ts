// Quick games (R44-4): the admin's browser picks each game's players and map; the server makes the games.
import * as mapgen from './maps/mapgen.ts';
import type { StarOdds } from './maps/mapgen.ts';

export type MapChoice = { id: string; name: string; max_players: number; private?: boolean };
export type QuickGame = { players?: number; ais?: number; ai_level?: string; map_id?: string; random_map?: mapgen.StarMap; label: string };
/** A solo quick game: one open seat and `ais` AI seats at `level` (decided 2026-12-23). */
export type Solo = { ais: number; level: string };
export const SOLO_AIS: [number, number] = [1, 11];

export const QUICK_MAX = 10;
export const PLAYERS: [number, number] = [2, 8];
/** How often a game gets a map made for it rather than an existing one. */
export const GENERATED_SHARE = 0.3;

/** `count` games of 2 to 8 players (or, `solo`, one player and its AIs), each on a random public map that seats them,
 * or a generated one. */
export function planQuickGames(count: number, maps: MapChoice[], odds?: StarOdds, rnd: () => number = Math.random, solo?: Solo): QuickGame[] {
	const out: QuickGame[] = [];
	for (let i = 0; i < count; i++) {
		const n = solo ? solo.ais + 1 : PLAYERS[0] + Math.floor(rnd() * (PLAYERS[1] - PLAYERS[0] + 1));
		const seats = solo ? { ais: solo.ais, ai_level: solo.level } : { players: n };
		const fit = maps.filter((m) => !m.private && m.max_players >= n);
		if (!fit.length || rnd() < GENERATED_SHARE) {
			const stars = Math.min(mapgen.MAX_STARS, Math.max(mapgen.MIN_STARS, Math.round(n * (12 + rnd() * 8))));
			out.push({ ...seats, random_map: mapgen.generate(stars, n, rnd(), { odds }), label: `generated map, ${stars} stars` });
		} else {
			const m = fit[Math.floor(rnd() * fit.length)];
			out.push({ ...seats, map_id: m.id, label: m.name });
		}
	}
	return out;
}

/** The body of a quick solo game for the player who asks (decided 2026-12-23): them and `ais` AIs of random levels,
 * races at random, on a map generated for it, standard rules, no turn time limit (the AIs move at once). */
/** "2026-12-23 10:25", in the player's own time zone. */
export function stamp(d: Date): string {
	const p = (n: number) => String(n).padStart(2, '0');
	return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

export function soloGameBody(ais: number, odds?: StarOdds, rnd: () => number = Math.random, now: Date = new Date()) {
	const n = ais + 1;
	const stars = Math.min(mapgen.MAX_STARS, Math.max(mapgen.MIN_STARS, Math.round(n * (12 + rnd() * 8))));
	return {
		name: `Solo game against ${ais} AI${ais > 1 ? 's' : ''}, ${stamp(now)}`,
		visibility: 'invite',            // nobody else can join: every seat is taken anyway
		creator_plays: true,
		seats: [{ kind: 'open' }, ...Array.from({ length: ais }, () => ({ kind: 'ai', ai_level: 'random' }))],
		settings: {
			map_id: 'original', random_map: mapgen.generate(stars, n, rnd(), { odds }), scenario: 'standard',
			race_choice: 'random', deadline_days: null, deadline_minutes: null
		}
	};
}
