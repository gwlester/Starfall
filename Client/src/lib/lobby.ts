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

/** The game's settings as one readable line. */
export function settingsText(st: Json, map?: Json): string {
	const bits = [
		...(map ? [`map: ${map.name} (${map.stars} stars, up to ${map.max_players} players)`] : []),
		st.turns ? `${st.turns} turns` : 'no turn limit',
		st.deadline_days ? `${st.deadline_days}-day turn deadline` : 'no deadline',
		`scenario ${st.scenario}`,
		`stars from ${st.star_source}`,
		`opening purchase ${st.opening_purchase ? 'on' : 'off'}`
	];
	if (st.shared_races) bits.push('players may share a race');
	if (st.expanded_tech) bits.push('expanded technology');
	if (st.capture_the_flag) bits.push('Capture the Flag');
	if (st.disasters && st.disasters !== 'off') bits.push(`disasters ${st.disasters}`);
	const leave: Record<string, string> = {
		ai: `an AI (${st.takeover_level || 'balanced'}) takes over`,
		remove: 'empire removed',
		freeze: 'empire frozen'
	};
	bits.push(`leaving player: ${leave[st.kicked_policy] || st.kicked_policy}`, `rejoins allowed: ${st.rejoin_limit || 0}`);
	if (st.optional_rules?.length) bits.push(`optional rules: ${st.optional_rules.join(', ')}`);
	return bits.join(' · ');
}
