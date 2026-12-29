// What a player lost in one event of a turn's report: ships and colonies (great losses), and people, buildings and buoys (small ones).
import type { Json } from '../api.ts';

type Ships = Record<string, number>;
export interface Loss {
	ships?: Ships;
	/** Ships somebody else has now. */
	taken?: Ships;
	/** What became of a colony of mine. */
	colony?: { how: 'conquered' | 'won' | 'collapsed' | 'plague' | 'gone' | 'left' | 'taken' | 'empty'; by?: string; left?: number };
	empire?: true;
	people?: number;
	factories?: number;
	bases?: number;
	buoys?: number;
	swarm?: number;
	/** A colony that was occupied already, and is held by another now. */
	heldBy?: string;
}

const add = (into: Ships, more: Ships | undefined) => {
	for (const [k, n] of Object.entries(more || {})) if (n) into[k] = (into[k] || 0) + n;
	return into;
};
export const addShips = add;
const count = (s: Ships | undefined) => Object.values(s || {}).reduce((a, b) => a + b, 0);

function found(e: Json, me: string): Loss {
	const mine = e.owner === me;
	switch (e.type) {
		case 'battle': return { ships: (e.rounds as Json[]).reduce((s: Ships, r) => add(s, r.destroyed?.[me]), {}) };
		case 'colony_attack': {
			const rounds: Json[] = e.rounds || [];
			if (e.attacker === me) return { ships: rounds.reduce((s: Ships, r) => add(s, r.attackers_lost), {}) };
			return mine ? { bases: rounds.reduce((n, r) => n + count(r.bases_lost), 0), ...(e.outcome === 'conquered' && { colony: { how: 'conquered', by: e.attacker } }) } : {};
		}
		case 'explored': case 'exploration_failed': return { ships: add({}, e.lost) };
		case 'scouts_sent_away': return e.visitor === me ? { ships: add({}, { scout: e.lost }) } : {};
		case 'traders_chased': return mine ? { ships: add({}, e.lost), taken: Object.values(e.taken as Record<string, Ships>).reduce((s: Ships, x) => add(s, x), {}) } : {};
		case 'people_lost': return { people: e.count };
		case 'colony_conquered': return e.by && e.by !== me ? { heldBy: e.by } : {};
		case 'colony_abandoned': return (e.participants?.at(-1) ?? me) === me ? { colony: { how: e.cause === 'plague' ? 'plague' : 'gone' } } : {};
		case 'hold_lost': return { colony: { how: e.how, by: e.how === 'left' ? e.owner : e.by } };
		case 'overpopulation': return { people: e.lost };
		case 'production': return { people: e.died, ...(e.collapsed && { colony: { how: 'collapsed', left: e.population || 0 } }) };
		case 'assimilation': return e.how === 'done' && e.by !== me ? { colony: { how: 'won', by: e.by } } : {};
		case 'player_eliminated': return e.player === me ? { empire: true } : {};
		case 'ravaged': return mine ? { people: e.killed } : {};
		case 'factories_destroyed': return mine ? { factories: e.destroyed } : {};
		case 'plague': return mine ? { people: e.killed } : {};
		case 'swarm_broken': return mine ? { swarm: 1 } : {};
		case 'swarm_cut': return mine ? { swarm: e.destroyed } : {};
		case 'buoy_silent': return { buoys: e.at.length };
		case 'disaster':
			if (e.kind === 'flare') return { ships: add({}, e.ships[me]), people: (e.colonies as Json[]).reduce((n, c) => n + (c.owner === me ? c.killed : 0), 0) };
			return mine ? { people: e.killed, factories: e.factories, bases: e.bases } : {};
	}
	return {};
}

/** What I lost by this event, or null. */
export function lossOf(e: Json, me: string): Loss | null {
	const out = Object.fromEntries(Object.entries(found(e, me)).filter(([k, x]) => (k === 'ships' || k === 'taken' ? count(x as Ships) : x))) as Loss;
	return Object.keys(out).length ? out : null;
}
export const great = (l: Loss | null): boolean => !!l && !!(l.ships || l.taken || l.colony || l.empire);
