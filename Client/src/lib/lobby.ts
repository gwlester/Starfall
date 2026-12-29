// Small helpers for the lobby pages.
import type { Json } from './api';

/** A seat's side: a race id (or null: any free one), or "human" with a name and color. */
export type Ident = { race: string | null; name?: string; color?: string };

export const when = (t?: number | null): string => (t ? new Date(t * 1000).toLocaleString() : '');

export const RACE_MODES: Record<string, string> = {
	pick: 'each player picks a race or Human',
	by_seat: 'set by entry point',
	random: 'assigned at random'
};

/** One line saying where a game stands. */
export function gameState(g: Json): string {
	if (g.status === 'lobby') return 'not started';
	if (g.status === 'finished') return 'finished';
	return `turn ${g.turn}${g.turns ? ` of ${g.turns}` : ' (no turn limit)'}${g.phase === 'opening' ? ' (opening purchase)' : ''}`;
}

/** Who sits in a seat, in a few words. */
export function seatLabel(s: Json): string {
	if (s.kind === 'ai') return `AI (${s.ai_level})`;
	if (s.user) return s.display || s.user;
	if (s.kind === 'invite') return `invited: ${s.invite_display || s.invite}`;
	return 'open';
}

/** The turn time limit, in a few words. */
export function timeLimit(st: Json): string {
	if (st?.deadline_minutes) return `${st.deadline_minutes} minute${st.deadline_minutes > 1 ? 's' : ''} per turn (real time)`;
	if (st?.deadline_days) return `${st.deadline_days} day${st.deadline_days > 1 ? 's' : ''} per turn`;
	return 'no time limit';
}

/** Time left in the turn: minutes and seconds in a real-time game ("4:07"), else days and hours ("2 d 5 h"). */
export function timeLeft(deadline: number | null | undefined, realTime: boolean, now: number): string {
	if (!deadline) return '';
	const s = Math.max(0, Math.floor(deadline - now));
	if (realTime) return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
	const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600);
	if (!d && !h) return s ? 'under 1 h' : '0 h';
	return d ? `${d} d ${h} h` : `${h} h`;
}

/** Names for ids in the settings (optional rules, ways to win), from /api/options. */
export type Names = Record<string, string>;

const LEAVE: Record<string, string> = { remove: 'their empire is removed', freeze: 'their empire is frozen' };
const SCENARIOS: Record<string, string> = { standard: 'standard (enter from the edge)', space_gamer_2: 'quick start (home colonies)' };

/** The way to win by terran planets: how many it takes depends on the map (Server/board/rules.py). `about`: the map is still to be made. */
export const terranText = (n: number, about = false): string => `Control ${about ? 'about ' : ''}${n} terran planets`;
/** The number for a map of the options, or for a random one with so many stars. */
export function terranGoal(o: Json, mapId: string | null | undefined, stars: number): number {
	return mapId ? (o.maps?.find((m: Json) => m.id === mapId)?.terran_goal ?? 10) : Math.max(3, Math.round(stars * (o.random_map?.terran_goal_per_star ?? 0)));
}

/** The game's settings as [what, value] rows. */
export function settingsList(st: Json, map?: Json, names: Names = {}): [string, string][] {
	const rows: [string, string][] = [];
	if (map) rows.push(['Map', `${map.name} (${map.stars} stars, up to ${map.max_players} players)`]);
	rows.push(['Turn time limit', timeLimit(st)]);
	if (st.deadline_days || st.deadline_minutes)
		rows.push(['Missing the time limit', st.missed_turn === 'skip' ? 'the turn is skipped (played as if ended without orders)' : 'the player leaves the game']);
	rows.push(['Game length', st.turns ? `${st.turns} turns` : 'no turn limit']);
	if (st.win_conditions?.length) rows.push(['Ways to win', st.win_conditions.map((w: string) => (w === 'terran10' ? terranText(st.terran_goal || 10, st.terran_about) : names[w] || w)).join('; ')]);
	rows.push(['Scenario', SCENARIOS[st.scenario] || st.scenario]);
	rows.push(['Opening purchase', st.scenario && st.scenario !== 'standard' ? 'none (only in the standard scenario)' : st.opening_purchase ? 'on' : 'off']);
	rows.push(['Races', `${RACE_MODES[st.race_choice] || st.race_choice || 'each player picks'}${st.shared_races ? '; players may share a race' : ''}`]);
	rows.push(['Technology', st.expanded_tech ? 'expanded variant' : 'standard']);
	rows.push(['Capture the Flag', st.capture_the_flag ? 'on' : 'off']);
	rows.push(['Random disasters', st.disasters || 'off']);
	rows.push(['Bioweapons', st.bioweapons ? 'on' : 'off']);
	rows.push(['A player who leaves', LEAVE[st.kicked_policy] || `an AI (${st.takeover_level || 'balanced'}) takes over`]);
	rows.push(['Times a player may be let back in', String(st.rejoin_limit || 0)]);
	rows.push(['Colonies share research', st.shared_research ? 'on (the EDP they pay for a technology adds up)' : 'off (each colony pays for a technology alone)']);
	rows.push(['Other optional rules', st.optional_rules?.length ? st.optional_rules.map((r: string) => names[r] || r).join('; ') : 'none']);
	return rows;
}

/** The game's settings as one readable line. */
export function settingsText(st: Json, map?: Json, names: Names = {}): string {
	return settingsList(st, map, names).map(([k, v]) => `${k}: ${v}`).join(' · ');
}

/** The rows of a player's record (Server/app/records.py): what they are called, and what they say. */
export const RECORD: [string, (r: Json) => string][] = [
	['Games', (r) => String(r.games)], ['Won', (r) => String(r.won)], ['Lost', (r) => String(r.lost)],
	['· of these resigned', (r) => String(r.resigned)], ['· of these removed for missing the time limit', (r) => String(r.kicked)],
	['Points in all', (r) => String(r.points)], ['Average points', (r) => (r.finished ? String(r.average_points) : '–')],
	['Average place', (r) => (r.finished ? `${r.average_place} of ${r.average_empires}` : '–')]
];
/** What others see of it before a game starts. */
export function recordText(r: Json | undefined): string {
	if (!r) return '';
	if (!r.games) return 'no games against people yet';
	const left = [r.resigned && `resigned from ${r.resigned}`, r.kicked && `removed from ${r.kicked} for missing the time limit`].filter(Boolean).join(', ');
	return `${r.games} game${r.games === 1 ? '' : 's'} against people, ${r.won} won${left ? `; ${left}` : ''}`;
}

/** A template (Server/app/templates.py) in a line: the map, the players, how long, how fast, and what is out of the ordinary. */
export function templateText(f: Json, maps: Json[]): string {
	const s = f.settings || {}, seats: Json[] = f.seats || [], ais = seats.filter((x) => x.kind === 'ai').length, open = seats.length - ais;
	const map = maps.find((m) => m.id === s.map_id);
	const more = [s.expanded_tech && 'expanded technology', s.capture_the_flag && 'Capture the Flag', s.disasters && s.disasters !== 'off' && `disasters: ${s.disasters}`, s.bioweapons && 'bioweapons',
		s.optional_rules?.length && `${s.optional_rules.length} optional rule${s.optional_rules.length > 1 ? 's' : ''}`].filter(Boolean);
	return [f.random_stars ? `a new random map (${f.random_stars} stars)` : map ? `${map.name} (${map.stars} stars)` : 'its map is gone: the original map is used',
		`${seats.length} players (${[open && `${open} open`, ais && `${ais} AI`].filter(Boolean).join(', ')})`, s.turns ? `${s.turns} turns` : 'no turn limit', timeLimit(s), ...more].join(' · ');
}

/** A name for a copy that none of `taken` has: "X (copy)", "X (copy 2)", … of at most 60 characters. */
export function newName(name: string, taken: string[]): string {
	const base = name.replace(/ \(copy(?: \d+)?\)$/, ''), used = new Set(taken.map((t) => t.toLowerCase()));
	for (let i = 1; ; i++) {
		const end = i > 1 ? ` (copy ${i})` : ' (copy)', made = base.slice(0, 60 - end.length).trimEnd() + end;
		if (!used.has(made.toLowerCase())) return made;
	}
}
