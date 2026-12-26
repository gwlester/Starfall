// Tutorial mode (ToDo 8): the screen's side of each step. The steps come from the server (data/tutorial.json),
// which checks again the ones that change the game; here each click is checked at once, wrong ones explained.
import type { Json } from '#lib/api.ts';

export type FleetSpec = { only: string } | { has: string[] };
export type Step = { id: string; do: string; say: string; highlight?: string[]; fleet?: FleetSpec; star?: string;
	tab?: string; to?: string; at?: string; count?: number; research?: Record<string, number>; want?: Record<string, unknown> };

/** Steps the server checks before the tutorial goes on. */
export const SERVER_CHECKED = ['split', 'merge', 'move', 'debark', 'production', 'standing'];

export const matches = (ships: Record<string, number>, spec?: FleetSpec) => {
	if (!spec) return true;
	const have = Object.entries(ships).filter(([, n]) => n > 0).map(([k]) => k);
	if ('only' in spec) return have.length === 1 && have[0] === spec.only;
	return spec.has.every((t) => have.includes(t));
};

/** My fleets a step is about. */
export const fleetsFor = (v: Json, step: Step): Json[] => (v.fleets || []).filter((f: Json) => f.mine && matches(f.ships, step.fleet));

/** The step's highlight selectors, with {fleet} filled in. */
export function selectors(v: Json, step: Step): string[] {
	const ids = fleetsFor(v, step).map((f: Json) => f.id);
	return (step.highlight || []).flatMap((s) => (s.includes('{fleet}') ? ids.map((id: string) => s.replaceAll('{fleet}', id)) : [s]));
}

const kind = (step: Step) => (!step.fleet ? 'ships' : 'only' in step.fleet ? `${step.fleet.only}s` : step.fleet.has.map((t) => t + 's').join(' and '));
const dig = (x: unknown, path: string) => path.split('.').reduce<unknown>((d, k) => (d && typeof d === 'object' ? (d as Record<string, unknown>)[k] : undefined), x);

export type Ctx = { v: Json; selected: string | null; starSel: string | null; tab: string; moves: Record<string, unknown>;
	debarks: Record<string, Json[]>; before: Record<string, unknown>; standing?: Json | null; fstand?: Record<string, Json> };
/** done: the step is complete on screen; hint: what to say about a wrong click (it stays up); nudge: what to do first
 * (shown only while it applies); revert: fleets whose new move to undo. */
export type Verdict = { done: boolean; hint?: string; revert?: string[]; nudge?: string };

export function judge(step: Step, c: Ctx): Verdict {
	const v = c.v, name = (id: string) => (v.fleets.find((f: Json) => f.id === id) || {}).name || id;
	const fits = new Set(fleetsFor(v, step).map((f: Json) => f.id));
	switch (step.do) {
		case 'open_star':
			return { done: c.starSel === step.star, hint: c.starSel && c.starSel !== step.star ? `That is ${c.starSel}. Tap ${step.star}, the highlighted star.` : undefined };
		case 'select_fleet':
			if (c.selected && fits.has(c.selected)) return { done: true };
			return { done: false, hint: c.selected ? `That is '${name(c.selected)}'. Tap the fleet of ${kind(step)}.` : undefined };
		case 'open_tab':
			return { done: c.tab === step.tab };
		case 'split': {
			const sizes = fleetsFor(v, step).map((f: Json) => Object.values(f.ships as Record<string, number>).reduce((a, b) => a + b, 0));
			if (sizes.length >= 2 && sizes.includes(step.count!)) return { done: true };
			if (sizes.length >= 2) return { done: false, hint: `Split off exactly ${step.count}: open Manage fleets again and move ships back or over.` };
			return { done: false, nudge: c.selected && fits.has(c.selected) ? undefined : `First tap the fleet of ${kind(step)}, so its Manage fleets button shows.` };
		}
		case 'move': {
			const changed = Object.keys({ ...c.moves, ...c.before }).filter((id) => c.moves[id] !== c.before[id]);
			const revert: string[] = [];
			let hint: string | undefined, done = false;
			for (const id of changed) {
				const to = c.moves[id];
				if (to === undefined) continue;                      // an undo: fine
				if (fits.has(id) && to === step.to && c.before[id] == null) done = true;
				else {
					revert.push(id);
					hint = !fits.has(id) ? `Not '${name(id)}': send a fleet of ${kind(step)} to ${step.to}.`
						: c.before[id] != null ? `'${name(id)}' already has its orders. Select the other fleet of ${kind(step)}.`
						: `That is ${to === null ? 'a stop order' : typeof to === 'string' ? to : 'empty space'}. Send it to ${step.to}, the highlighted star.`;
				}
			}
			const already = Object.entries(c.before).some(([id, to]) => fits.has(id) && to === step.to);
			const nudge = !done && !already && !(c.selected && fits.has(c.selected) && c.before[c.selected] == null)
				? `First select the fleet of ${kind(step)} (tap it on the map or in Fleets).` : undefined;
			return { done: done || already, hint, revert, nudge };
		}
		case 'debark': {
			const ok = Object.entries(c.debarks).some(([id, all]) => fits.has(id) && all.some((d: Json) => d.count > 0)
				&& (v.fleets.find((f: Json) => f.id === id) || {}).at === step.at);
			return { done: ok };
		}
		case 'merge':
			return { done: fits.size > 0 };
		case 'production': {
			const P = v.production;
			if (!P?.submitted) return { done: false };
			const short = Object.entries(step.research || {}).find(([t, ip]) => (P.order || []).reduce((a: number, e: Json) => a + (+(e.research || {})[t] || 0), 0) < ip);
			return short ? { done: false, hint: `Put at least ${short[1]} EDP into ${short[0].replace(/_/g, ' ')}, then submit again.` } : { done: true };
		}
		case 'standing': {
			const want = Object.entries(step.want || {});
			const ok = (x: Json | null | undefined) => !!x && want.every(([k, val]) => dig(x, k) === val);
			if (!step.fleet) return { done: ok(c.standing) };
			return { done: Object.entries(c.fstand || {}).some(([id, x]) => fits.has(id) && ok(x)) };
		}
		default:
			return { done: false };
	}
}
