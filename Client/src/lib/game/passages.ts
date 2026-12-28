// Wormholes and gates: ways from one place to another that do not lead through the space between.
import type { Json } from '../api.ts';
import type { Pt } from './geo.ts';
import { coord, placeStar } from './text.ts';

/** An order to go through: a wormhole by its id and the end (0 or 1) where the fleet comes out, or "gate" from one star to another. */
export interface Jump { way: string; start: string | null; to: number | string }
export interface End { pos: Pt; star: string | null }
/** One direction of a passage. `far`: null while I do not know where it leads. `closed`: the turn in which it opens again. `loose`: one end wanders (null: I cannot tell). */
export interface Way { key: string; name: string; jump: Jump; near: End; far: End | null; loose: boolean | null; closed: number }

/** A fleet at the near end has a goal of its own only while it waits there. */
export const sameJump = (a: Jump | null | undefined, b: Jump) => !!a && a.way === b.way && a.to === b.to && (a.start ?? null) === b.start;
/** Is this fleet at that end? */
export const atEnd = (f: Json, e: End): boolean => (e.star ? f.at === e.star : !!f.pos && f.pos[0] === e.pos[0] && f.pos[1] === e.pos[1]);
export const endText = (e: End) => (e.star ? placeStar(e.star) : `empty space at ${coord(e.pos)}`);

/** Everything I could send a fleet through. `starPos`: where a star is. */
export function ways(view: Json | null, starPos: (name: string) => Pt): Way[] {
	const p = view?.passages, out: Way[] = [];
	if (!p) return out;
	for (const w of p.wormholes as Json[]) for (const to of [0, 1]) {
		const near = w.ends[1 - to] as End | null;
		if (near) out.push({ key: `${w.id}:${to}`, name: `wormhole ${w.name}`, jump: { way: w.id, start: null, to }, near, far: w.ends[to], loose: w.loose, closed: w.closed });
	}
	for (const a of p.gates as Json[]) for (const b of p.gates as Json[]) if (a.star !== b.star)
		out.push({ key: `gate:${a.star}:${b.star}`, name: 'gate', jump: { way: 'gate', start: a.star, to: b.star }, near: { pos: starPos(a.star), star: a.star },
			far: { pos: starPos(b.star), star: b.star }, loose: false, closed: Math.max(a.closed, b.closed) });
	return out;
}
/** The one a jump order means, if it is still there. */
export const wayOf = (all: Way[], j: Jump | null | undefined) => all.find((w) => sameJump(j, w.jump));
/** "wormhole Ember to 'Sirius'" */
export const wayText = (w: Way) => `${w.name} to ${w.far ? endText(w.far) : 'an unknown place'}`;

/** What ruins on a star turned out to be. */
export const RUIN: Record<string, string> = { gate: 'a gate that still works', archive: 'an archive nobody has read yet: whoever settles here first can', empty: 'an archive that has been read', rubble: 'nothing but rubble' };
