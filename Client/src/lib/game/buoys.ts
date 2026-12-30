// Sensor buoys: their kinds ("2x16" sees 2 units far for 16 turns), what a fleet has aboard, and where it will leave them.
import type { Json } from '../api.ts';
import type { Pt } from './geo.ts';
import { placeDest, plural } from './text.ts';

export type Load = Record<string, number>;
export interface Lay { share: number; count: number; kind: string | null }
export interface Line { start: string | Pt; to: string | Pt; every: number; kind: string | null }
/** What a fleet is to have aboard, chosen by hand; or that it fills up by itself again. */
export type LoadOrder = { aboard: Load } | { auto: true };

export const rangeOf = (kind: string) => +kind.split('x')[0];
export const kindText = (kind: string) => `${plural(rangeOf(kind), 'unit', 'units')}, ${kind.split('x')[1]} turns`;
export const countOf = (l: Load) => Object.values(l).reduce((n, k) => n + k, 0);
/** The biggest, which are the best, come first: that is the order in which they are left behind. */
export const bestFirst = (l: Load, sizes: Load) => Object.keys(l).filter((k) => l[k] > 0).sort((a, b) => sizes[b] - sizes[a] || (a < b ? -1 : 1));
export const spaceOf = (l: Load, sizes: Load) => Object.entries(l).reduce((n, [k, m]) => n + (sizes[k] ?? 1) * m, 0);
export const loadText = (l: Load, sizes: Load) => bestFirst(l, sizes).map((k) => `${l[k]} (${kindText(k)})`).join(', ') || 'none';
/** What so many buoys cost: `per` sizes for one EDP. */
export const buoyPrice = (offer: Json, l: Load) => Math.ceil(offer.kinds.reduce((n: number, k: Json) => n + (l[k.kind] || 0) * k.size, 0) / offer.per);
/** How many buoys of one kind so many whole EDP buy, and how many EDP a number of them takes. */
export const buoysFor = (offer: Json, kind: Json, edp: number) => Math.floor((edp * offer.per) / kind.size);
export const edpFor = (offer: Json, kind: Json, n: number) => Math.ceil((n * kind.size) / offer.per);
/** What my colonies at a star keep. */
export function storeAt(colonies: Json[], star: string | null): Load {
	const out: Load = {};
	for (const c of colonies) if (star && c.star === star && c.status !== 'conquered') for (const [k, n] of Object.entries((c.buoys ?? {}) as Load)) out[k] = (out[k] || 0) + n;
	return out;
}
/** The kinds of the next buoys left behind, one by one; `kind`: only of this kind. Takes them out of `l`. */
export function takeOut(l: Load, sizes: Load, n: number, kind: string | null): string[] {
	const out: string[] = [];
	while (out.length < n) {
		const k = kind ?? bestFirst(l, sizes)[0];
		if (!k || !l[k]) break;
		l[k]--;
		out.push(k);
	}
	return out;
}
export const lineText = (l: { start: string | Pt; to: string | Pt; every: number }) => `from ${placeDest(l.start)} to ${placeDest(l.to)}, one every ${plural(l.every, 'unit', 'units')}`;
/** A click on the map is this far from a star: more exact than anybody can click. */
export const near = (p: Pt): Pt => [Math.round(p[0] * 10) / 10, Math.round(p[1] * 10) / 10];
