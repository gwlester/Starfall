// Spending a production phase: what each colony's plan costs, and which techs the plan completes (a tech one colony
// finishes can be used by that colony's own purchases and by the colonies after it, in star-name order).
import type { Json } from '../api.ts';
import { nice, plural } from './text.ts';
import { buoyPrice, countOf } from './buoys.ts';

export interface Plan { emigrate: number; ships: Record<string, number>; installations: Record<string, number>; research: Record<string, number>;
	/** For a plague project: after how many turns that plague shall break out. */
	delays?: Record<string, number>;
	/** EDP put into making the planet better. */
	terraform?: number; swarm?: number;
	/** Deception: what the colony looks like to others (absent: as before). */
	mask?: string;
	/** Deception: fleets and colonies that do not exist. */
	illusions?: Illusion[];
	/** Sensor buoys for the store. */
	buoys?: Record<string, number>;
	/** EDP paid to keep the people of a conquered colony quiet. */
	watch?: number }

export type Illusion = { ship: string; count: number } | { star: string; planet: number; look: string };
export const illusionText = (i: Illusion) => ('ship' in i ? `a fleet of ${i.count} ${nice(i.ship)}` : `a colony at ${i.star} planet ${i.planet + 1} that looks ${i.look}`);
/** How many more illusions all the plans together may make. */
export const illusionsLeft = (P: Json, plans: Record<string, Plan>): number =>
	Math.max(0, ...P.colonies.map((c: Json) => c.illusion_offer?.left ?? 0)) - Object.values(plans).reduce((n, o) => n + (o.illusions?.length ?? 0), 0);

export const ckey = (c: Json) => c.star + '#' + c.planet;
export const SHIP_LABEL: Record<string, string> = { scout: 'Scouts', corvette: 'Corvettes', cruiser: 'Cruisers', dreadnought: 'Dreadnoughts',
	survey_ship: 'Survey ships', trader_small: 'Small traders', trader_medium: 'Medium traders', trader_large: 'Large traders',
	carrier_1: 'Carriers I', carrier_2: 'Carriers II', carrier_3: 'Carriers III', carrier_4: 'Carriers IV', habitat_ship: 'Habitat ships',
	patrol_boat: 'Patrol boats (cannot leave)', gunboat: 'Gunboats (cannot leave)', monitor: 'Monitors (cannot leave)' };
/** Patrol boats a carrier takes along (rule Boats and carriers). */
export const DECK: Record<string, number> = { carrier_1: 10, carrier_2: 20, carrier_3: 30, carrier_4: 40 };
export const deckOf = (ships: Record<string, number>) => Object.entries(ships).reduce((n, [t, k]) => n + (DECK[t] || 0) * k, 0);
/** What a fleet with carriers or boats has room for, in words (empty when there are none). */
export function boatsText(ships: Record<string, number>): string {
	const room = deckOf(ships), n = ships.patrol_boat || 0, fixed = (ships.gunboat || 0) + (ships.monitor || 0);
	if (!room && !n && !fixed) return '';
	const over = n - room;
	return [room ? `${n} of ${room} places for patrol boats taken` : '', over > 0 || fixed ? 'Boats without a place on a carrier cannot leave: split them off to move the rest' : ''].filter(Boolean).join('. ') + '.';
}
export const INST_LABEL: Record<string, string> = { factory: 'Factories', missile_base: 'Missile bases', advanced_missile_base: 'Advanced missile bases',
	planet_shield: 'Planet shield', mega_missile_base: 'Mega missile bases', climate_control: 'Climate control (planet improves one class)', jump_gate: 'Jump gate (2 parts)', gravity_well: 'Gravity well' };
/** Installations a planet can have only so many of. */
export const FULL: Record<string, [string, number]> = { jump_gate: ['gate', 2], gravity_well: ['gravity_well', 1] };

export const factoryLimit = (techs: Set<string>, pop: number): number | null =>
	techs.has('robotic_industry') ? null : !techs.has('industrial_technology') ? 0 : pop * (techs.has('improved_industrial_technology') ? 2 : 1);
export const factoryCost = (techs: Set<string>) => (techs.has('robotic_industry') ? 3 : 4);

/** Million people a transport built now can hold (rule Enhanced life support). */
export const holds = (techs: Set<string>) => (techs.has('life_support_4') ? 8 : techs.has('life_support_3') ? 4 : techs.has('life_support_2') ? 2 : 1);

export function shipCost(P: Json, t: string, n: number): number {
	const c = P.costs.ships[t];
	return c.pair ? Math.floor(n / 2) * c.pair + (n % 2) * c.cost : n * c.cost;
}

/** Techs the plans complete, up to and including colony `upto` (all colonies when omitted). */
export function techsAfter(P: Json, plans: Record<string, Plan>, upto?: string): Set<string> {
	const done = new Set<string>(P.techs), before: Record<string, number> = {};     // before: paid by the colonies before this one, where they share
	for (const c of P.colonies) {
		const o = plans[ckey(c)];
		for (const [t, ip] of Object.entries(o?.research || {})) {
			const r = c.research.find((x: Json) => x.id === t);
			if (r && !done.has(t) && ip > 0 && r.paid + (before[t] || 0) + ip >= r.cost) done.add(t);
			if (P.shared_research) before[t] = (before[t] || 0) + ip;
		}
		if (upto && ckey(c) === upto) break;
	}
	return done;
}

/** What a tech still costs at a colony; where colonies share research, less what the others are to pay in these plans. */
export function toGo(P: Json, plans: Record<string, Plan>, c: Json, r: Json): number {
	const others = P.shared_research ? P.colonies.filter((x: Json) => ckey(x) !== ckey(c)).reduce((n: number, x: Json) => n + (plans[ckey(x)]?.research[r.id] || 0), 0) : 0;
	return Math.max(0, r.cost - r.paid - others);
}

/** What a colony spends: in all, and by the sections of the production window. */
export interface Spent { total: number; transports: number; bonus: number; hardware: number; research: number; people: number }
export function spend(P: Json, plans: Record<string, Plan>, c: Json): Spent {
	const o = plans[ckey(c)], e = o.emigrate || 0, bonus = e ? Math.min(Math.floor(e / 3), c.bonus_limit) : 0;
	const have = techsAfter(P, plans, ckey(c)), transports = Math.ceil((e + bonus) / holds(have));
	let hardware = 0, research = 0, people = transports;
	for (const [k, n] of Object.entries(o.ships)) hardware += shipCost(P, k, n);
	const fc = factoryCost(have);
	for (const [k, n] of Object.entries(o.installations)) hardware += n * (k === 'factory' ? fc : P.costs.installations[k]);
	for (const ip of Object.values(o.research)) research += ip;
	people += (o.terraform || 0) + (o.swarm || 0) + (maskOf(c, o) !== 'none' ? c.mask_offer.cost : 0) + (o.illusions?.length ? o.illusions.length * c.illusion_offer.cost : 0);
	if (o.buoys && c.buoy_offer) hardware += buoyPrice(c.buoy_offer, o.buoys);
	people += o.watch || 0;
	return { total: hardware + research + people, transports, bonus, hardware, research, people };
}

/** The mask a colony is to wear: the one chosen, or the one it has. It falls when the colony cannot pay for it. */
export const maskOf = (c: Json, o: Plan): string => (c.mask_offer && c.ip >= c.mask_offer.cost ? (o.mask ?? c.mask_offer.now ?? 'none') : 'none');

/** The most of something, up to `limit`, whose cost does not go over `have`. `cost` never falls as the number grows. */
export function most(have: number, limit: number, cost: (n: number) => number): number {
	let lo = 0, hi = Math.max(0, Math.floor(limit));
	while (lo < hi) {
		const mid = Math.ceil((lo + hi) / 2);
		if (cost(mid) <= have) lo = mid;
		else hi = mid - 1;
	}
	return lo;
}

/** How many turns a terraforming work still takes with `more` EDP put in now (null: not begun). */
export const worksTurns = (t: Json, more: number): number | null => (t.put + more > 0 ? Math.ceil(t.work / (t.put + more)) : null);

/** How many parts of a swarm are finished with `more` EDP put in now. */
export const swarmDone = (s: Json, more: number): number => Math.floor((s.put + more) / s.cost);

/** How far a colony can go with one thing (`set` puts a number of it in a plan), after all else in its plan. */
export function mostAt(P: Json, plans: Record<string, Plan>, c: Json, limit: number, set: (o: Plan, n: number) => void): number {
	return most(c.ip, Math.min(limit, c.ip * 8), (n) => {
		const o = plans[ckey(c)], mine: Plan = { ...o, ships: { ...o.ships }, installations: { ...o.installations }, research: { ...o.research }, buoys: { ...o.buoys } };
		set(mine, n);
		return spend(P, { ...plans, [ckey(c)]: mine }, c).total;
	});
}

/** What was typed into a number box, as a whole number from 0 to `max`; the box shows it when more was typed. */
export function typed(e: Event & { currentTarget: HTMLInputElement }, max: number): number {
	const n = Math.max(0, Math.round(+e.currentTarget.value || 0));
	if (n > max) e.currentTarget.value = String(max);
	return Math.min(n, max);
}

/** Does the colony fall apart with as many people as this plan leaves there? */
export const collapses = (c: Json, o: Plan): boolean => !!c.collapse && c.population_after_growth - (o.emigrate || 0) >= Math.max(1, c.collapse.at);

/** Colonies with something to allocate, and those without. */
export const earning = (P: Json): Json[] => P.colonies.filter((c: Json) => c.ip > 0);
export const idle = (P: Json): Json[] => P.colonies.filter((c: Json) => c.ip <= 0);
/** Why a colony has nothing to spend, and what happens there all the same. */
export const idleText = (c: Json): string => {
	const why = [c.assimilated_in != null ? 'its people are being won over' : !c.pays_ip ? 'recently conquered' : c.crowded ? 'overcrowded' : '',
		c.collapse && c.population_after_growth >= Math.max(1, c.collapse.at) ? 'will collapse' : '', c.mask_offer?.now ? 'its mask falls' : ''].filter(Boolean).join(', ');
	return `${c.star} ${c.planet + 1}${why ? ` (${why})` : ''}`;
};
/** What is bought, in a few words. */
export const hardwareText = (o: Plan): string => [...Object.entries(o.ships), ...Object.entries(o.installations)].filter(([, n]) => n > 0).map(([k, n]) => plural(n, nice(k), many(k))).concat(countOf(o.buoys ?? {}) ? [plural(countOf(o.buoys!), 'sensor buoy')] : []).join(', ');
const many = (k: string) => (INST_LABEL[k] ?? SHIP_LABEL[k] ?? nice(k) + 's').replace(/ \(.*/, '').toLowerCase();

/** The plans as saved on the server (or empty ones). */
export function plansFrom(P: Json): Record<string, Plan> {
	const out: Record<string, Plan> = {};
	for (const c of P.colonies) {
		const o = (P.order || []).find((x: Json) => x.star === c.star && x.planet === c.planet) || {};
		out[ckey(c)] = { emigrate: o.emigrate || 0, ships: { ...(o.ships || {}) }, installations: { ...(o.installations || {}) }, research: { ...(o.research || {}) }, ...(o.delays ? { delays: { ...o.delays } } : {}), ...(o.terraform ? { terraform: o.terraform } : {}), ...(o.swarm ? { swarm: o.swarm } : {}), ...(o.buoys ? { buoys: { ...o.buoys } } : {}), ...(o.watch ? { watch: o.watch } : {}), ...(o.mask ? { mask: o.mask } : {}), ...(o.illusions?.length ? { illusions: [...o.illusions] } : {}) };
	}
	return out;
}

/** What the server is sent: per colony only the non-zero parts. */
export function toOrder(P: Json, plans: Record<string, Plan>): Json[] {
	return P.colonies.map((c: Json) => {
		const o = plans[ckey(c)], e: Json = { star: c.star, planet: c.planet };
		const nz = (m: Record<string, number>) => Object.fromEntries(Object.entries(m).filter(([, n]) => n > 0));
		if (o.emigrate) e.emigrate = o.emigrate;
		if (Object.keys(nz(o.ships)).length) e.ships = nz(o.ships);
		if (Object.keys(nz(o.installations)).length) e.installations = nz(o.installations);
		if (Object.keys(nz(o.research)).length) e.research = nz(o.research);
		const picked = Object.fromEntries(Object.entries(o.delays || {}).filter(([k]) => o.research[k] > 0));
		if (Object.keys(picked).length) e.delays = picked;
		if (o.terraform) e.terraform = o.terraform;
		if (o.swarm) e.swarm = o.swarm;
		if (c.mask_offer && c.ip >= c.mask_offer.cost && (o.mask || c.mask_offer.now)) e.mask = maskOf(c, o);
		if (o.illusions?.length) e.illusions = o.illusions;
		if (Object.keys(nz(o.buoys ?? {})).length) e.buoys = nz(o.buoys!);
		if (o.watch) e.watch = o.watch;
		return e;
	});
}

/** The same text for the same content, whatever order its parts were filled in. */
const canon = (x: unknown): string => JSON.stringify(x, (_, v) => (v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1))) : v));

/** Plans not submitted yet, as text to keep on the device; null when they are just what the server has. */
export function keepPlans(P: Json, plans: Record<string, Plan>): string | null {
	const plan = toOrder(P, plans), base = canon(toOrder(P, plansFrom(P)));
	return canon(plan) === base ? null : JSON.stringify({ turn: P.production_turn, base, plan });
}

/** Kept plans again; null when there are none, or they are from another turn or older than what was submitted since. */
export function keptPlans(P: Json, text: string | null): Record<string, Plan> | null {
	try {
		const k = JSON.parse(text || 'null');
		return k && k.turn === P.production_turn && k.base === canon(toOrder(P, plansFrom(P))) ? plansFrom({ ...P, order: k.plan }) : null;
	} catch {
		return null;
	}
}

/** One line per colony of a submitted plan. */
export function planSummary(P: Json, plans: Record<string, Plan>, c: Json): string {
	const o = plans[ckey(c)], bits: string[] = [];
	if (o.emigrate) bits.push(`${o.emigrate} emigrate`);
	for (const [k, n] of Object.entries(o.ships)) if (n) bits.push(`${n} ${nice(k)}`);
	for (const [k, n] of Object.entries(o.installations)) if (n) bits.push(`${n} ${nice(k)}`);
	for (const [k, n] of Object.entries(o.research)) if (n) bits.push(`${n} EDP to ${nice(k)}`);
	if (o.terraform) bits.push(`${o.terraform} EDP to terraforming`);
	if (countOf(o.buoys ?? {})) bits.push(plural(countOf(o.buoys!), 'sensor buoy'));
	if (o.watch) bits.push(`${o.watch} EDP to counter-intelligence`);
	if (o.swarm) bits.push(`${o.swarm} EDP to the swarm`);
	if (maskOf(c, o) !== 'none') bits.push(`${c.mask_offer.cost} EDP for a mask (looks ${maskOf(c, o)})`);
	for (const i of o.illusions ?? []) bits.push(`illusion of ${illusionText(i)}`);
	return `${c.star} planet ${c.planet + 1}: ${bits.join(', ') || 'nothing'} (${spend(P, plans, c).total} of ${c.ip} EDP)`;
}

/** Opening purchase: scouts 3 each or 5 a pair, corvettes 8, plus level 1 research. */
export const openingCost = (scouts: number, corvettes: number, research: Record<string, number>) =>
	Math.floor(scouts / 2) * 5 + (scouts % 2) * 3 + corvettes * 8 + Object.values(research).reduce((a, b) => a + (b || 0), 0);
