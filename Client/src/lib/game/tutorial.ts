// Tutorial mode (ToDo 8): the screen's side of each step. The steps come from the server (data/tutorial.json),
// which checks again the ones that change the game; here each click is checked at once, wrong ones explained.
import type { Json } from '#lib/api.ts';

export type Step = { id: string; do: string; say: string; highlight?: string[]; fleet?: { only: string }; star?: string;
	tab?: string; to?: string; at?: string; count?: number };

/** Steps the server checks before the tutorial goes on. */
export const SERVER_CHECKED = ['split', 'move', 'debark', 'production'];

export const matches = (ships: Record<string, number>, spec?: { only: string }) => {
	if (!spec) return true;
	const have = Object.entries(ships).filter(([, n]) => n > 0).map(([k]) => k);
	return have.length === 1 && have[0] === spec.only;
};

/** My fleets a step is about. */
export const fleetsFor = (v: Json, step: Step): Json[] => (v.fleets || []).filter((f: Json) => f.mine && matches(f.ships, step.fleet));

/** The step's highlight selectors, with {fleet} filled in. */
export function selectors(v: Json, step: Step): string[] {
	const ids = fleetsFor(v, step).map((f: Json) => f.id);
	return (step.highlight || []).flatMap((s) => (s.includes('{fleet}') ? ids.map((id: string) => s.replaceAll('{fleet}', id)) : [s]));
}

const kind = (step: Step) => (step.fleet ? `${step.fleet.only}s` : 'ships');

export type Ctx = { v: Json; selected: string | null; starSel: string | null; tab: string; moves: Record<string, unknown>;
	debarks: Record<string, Json>; before: Record<string, unknown> };
/** done: the step is complete on screen; hint: what to say about a wrong click; revert: fleets whose new move to undo. */
export type Verdict = { done: boolean; hint?: string; revert?: string[] };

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
			return { done: false, hint: c.selected && fits.has(c.selected) ? undefined : `First tap the fleet of ${kind(step)}, so its Manage fleets button shows.` };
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
			return { done: done || already, hint, revert };
		}
		case 'debark': {
			const ok = Object.entries(c.debarks).some(([id, d]) => fits.has(id) && d && d.count > 0
				&& (v.fleets.find((f: Json) => f.id === id) || {}).at === step.at);
			return { done: ok };
		}
		case 'production':
			return { done: !!v.production?.submitted };
		default:
			return { done: false };
	}
}
