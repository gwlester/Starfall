// The research paths as the Research panel and the production window list them.
import type { Json } from '../api.ts';
import { nice } from './text.ts';

// (games begun before the paths were split have the first two)
const TRACKS = [['weapons', 'Weapons'], ['technology', 'Technology'], ['ship_speed', 'Ship speed'], ['warships', 'Warships'], ['defense', 'Defense'], ['industry', 'Industry'], ['shipboard', 'Shipboard'], ['life_support', 'Life support'], ['agriculture', 'Agriculture'], ['terraforming', 'Terraforming'], ['harvesting', 'Star harvesting'], ['gates', 'Wormholes and gates'], ['interdiction', 'Interdiction'], ['stealth', 'Stealth'], ['sensors', 'Sensors'], ['buoys', 'Sensor buoys'], ['foresight', 'Foresight'], ['deception', 'Deception'], ['medicine', 'Medicine'], ['bioweapons', 'Bioweapons'], ['projects', 'Plague projects']];
export const ICON: Record<string, string> = { owned: '✓', in_progress: '◐', available: '○', locked: '✕' };

export interface Path { id: string; label: string; rows: Json[] }

export const paths = (R: Json | null | undefined): Path[] => TRACKS.filter(([id]) => R?.tracks?.[id]?.length).map(([id, label]) => ({ id, label, rows: R!.tracks[id] }));

/** The same paths as one colony sees them: `can` marks what it can pay for, at its own price. */
export function pathsAt(R: Json | null | undefined, c: Json): Path[] {
	const here = new Map<string, Json>(c.research.map((r: Json) => [r.id, r]));
	const out = paths(R).map((p) => ({ ...p, rows: p.rows.map((t) => {
		const r = here.get(t.id);
		here.delete(t.id);
		return r ? { ...t, cost: r.cost, paid: r.paid, halved: r.halved, status: r.paid ? 'in_progress' : 'available', can: true } : t;
	}) }));
	const rest = [...here.values()].map((r) => ({ level: 1, effect: '', base_cost: r.cost, ...r, status: r.paid ? 'in_progress' : 'available', can: true }));
	return rest.length ? [...out, { id: 'other', label: 'Other', rows: rest }] : out;
}

/** What a closed path says of itself. */
export function pathText(rows: Json[]): string {
	const n = (s: string) => rows.filter((t) => t.status === s).length;
	return `${n('owned')} of ${rows.length} owned${n('in_progress') ? `, ${n('in_progress')} in progress` : ''}`;
}
/** What is to be paid for research now, in a few words. */
export const payText = (pays: Record<string, number>, ids?: string[]): string =>
	Object.entries(pays).filter(([t, n]) => n > 0 && (!ids || ids.includes(t))).map(([t, n]) => `${n} to ${nice(t)}`).join(', ');
