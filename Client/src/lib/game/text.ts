// Words for what the server sends: places, ships, planets, fleets and the turn reports. Plain text (Svelte escapes it).
import { addShips, great, lossOf } from './losses.ts';
import type { Json } from '../api.ts';
import type { Orders } from './orders.svelte.ts';
import type { End, Jump } from './passages.ts';
import type { Lay, Line } from './buoys.ts';

export const PLANET: Record<string, string> = { terran: 'terran', sub_terran: 'sub-terran', minimal_terran: 'minimal-terran', barren: 'barren', habitat: 'orbital habitat' };
const ROMAN = ['', 'I', 'II', 'III', 'IV'];
export const ADV: Record<string, string> = { beavers: 'cheap factories', bwbach: 'bigger colonies at red, orange and yellow stars',
	alp: 'fast terran growth, poor on other planets', badgers: 'fire first in combat' };
export const WHY: Record<string, string> = { turns: 'the last turn has been played', victory: 'a way to win was reached',
	last_human: 'one human player is left', humans: 'too few human players are left', admin: 'an admin ended it',
	last_standing: 'one capital is left standing' };

/** A species as a word: of a race, or people without one. */
export const SPECIES: Record<string, string> = { beavers: 'Beavers', bwbach: 'Bwbach', alp: 'Alp', badgers: 'Badgers', human: 'Humans' };
export const isProject = (id: string) => id.startsWith('plague_');
export const nice = (id: string) => (isProject(id) ? `plague against ${SPECIES[id.slice(7)] || id.slice(7)}` : id.replace(/^trader_(.*)/, '$1_trader').replace(/^carrier_(\d)/, (_, n) => 'carrier_' + ROMAN[+n]).replace(/_/g, ' '));
/** A plague somebody holds, in a few words. */
export const plagueText = (p: Json) => `level ${p.level} against ${SPECIES[p.against] || p.against}${p.hard ? ', hard to cure' : ''}${p.delay ? `, breaks out after about ${p.delay} turns` : ''}`;
/** Traders: ships that go to and fro between two stars by themselves. */
export const isTrader = (f: Json) => Object.keys(f.ships).length > 0 && Object.keys(f.ships).every((t) => t.startsWith('trader_'));
export const TRADER: Record<string, number> = { trader_small: 3, trader_medium: 6, trader_large: 12 };
export const holdOf = (ships: Record<string, number>) => Object.entries(ships).reduce((n, [t, k]) => n + (TRADER[t] || 0) * k, 0);
export const cargoText = (c: Record<string, number>) => Object.entries(c).map(([k, n]) => `${n} ${k}`).join(', ');
/** What a market sells and buys, in a few words. */
export function marketText(m: Json): string {
	const some = (o: Record<string, number>, f: (k: string, n: number) => string) => Object.entries(o).filter(([, n]) => n > 0).map(([k, n]) => f(k, n)).join(', ');
	const buys = some(m.prices, (k, n) => `${k} for ${n}`);
	if (!m.makes) return `buys ${buys || 'nothing you can bring'}${buys && m.exotic ? ' (exotic: from 2 less to 3 more)' : ''}`;
	return `has ${some(m.makes, (k, n) => `${n} ${k}`) || 'nothing'} to sell; buys ${m.takes && buys ? `${buys} (up to ${m.takes} of each)` : 'nothing'}, every 4 turns${m.purse ? `; ${m.purse} EDP earned by trade is waiting` : ''}`;
}
/** Parts of a swarm around the star; three are all there is room for. */
export const swarmText = (n: number) => (n >= 3 ? 'a complete swarm' : `${n} of 3 parts of a swarm`);
/** What else a colony has: a gate (or half of one) and a gravity well. */
export const devices = (c: Json) => (c.gate ? (c.gate > 1 ? ', a jump gate' : ', half a jump gate') : '') + (c.gravity_well ? ', a gravity well' : '') + (c.swarm ? `, ${swarmText(c.swarm)}` : '');
/** A terraforming work, in a few words. */
export const worksText = (w: Json) => `becomes ${PLANET[w.to]} in ${plural(w.left, 'turn')} (${w.put} EDP put in)`;
export const plural = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`;
const fmtN = (v: number) => v.toFixed(1).replace('-', '\u2212');
export const coord = (pt: number[]) => `(${fmtN(pt[0])}, ${fmtN(pt[1])})`;
export const placeStar = (n: string) => `'${n}'`;
/** A destination is a star name or a point. */
/** A few places, and how many more there are. */
export const spots = (at: number[][]) => { const one = [...new Set(at.map(coord))]; return one.slice(0, 3).join(', ') + (one.length > 3 ? ` and ${one.length - 3} more` : ''); };
export const placeDest = (d: string | number[] | null | undefined) => (!d ? '?' : typeof d === 'string' ? placeStar(d) : coord(d));
export const shipCount = (ships: Record<string, number>) => Object.values(ships).reduce((a, b) => a + b, 0);
/** Ships that never leave their star by themselves (carriers take patrol boats along). */
const FIXED = new Set(['patrol_boat', 'gunboat', 'monitor']);
/** Nothing but such ships: it stays where it is, and is found on the card of its star, not among the fleets. */
export const stationed = (f: Json): boolean => !!f.at && Object.keys(f.ships).length > 0 && Object.entries(f.ships).every(([t, n]) => !n || FIXED.has(t));

/** How many million people a fleet of mine carries: one in each transport, unless the server says who is in which. */
export const aboard = (f: Json): number => ['transport', 'transport_cet'].reduce((n, t) => n + (f.loads?.[t]?.reduce((a: number, b: number) => a + b, 0) ?? (f.ships?.[t] || 0)), 0);
export const shipsText = (ships: Record<string, number>) =>
	Object.entries(ships).map(([t, n]) => `${n} ${nice(t.replace('_cet', ''))}`).join(', ');

/** Ships of others as they were seen: how many of what, or only that some are there. */
export const DIM: Record<string, string> = { armed: 'some warships', other: 'some ships without weapons' };
export const seenText = (e: { ships: Record<string, number>; dim?: string }) => (e.dim ? DIM[e.dim] : shipsText(e.ships));

/** Where a forecast sees a fleet going (a star, a point, or "" when it cannot tell) and where it came from. */
export function wayText(f: Json): string {
	const from = f.came_from, to = f.bound_for;
	return [from == null ? '' : from === '' ? 'origin unknown' : `came from ${placeStar(from)}`,
		to == null ? '' : to === '' ? 'destination unknown' : `on its way to ${placeDest(to)}`].filter(Boolean).join(', ');
}
/** How old what I know of a star is, where I have nobody now. */
export const asOf = (sys: Json | undefined) => (sys?.seen == null ? '' : sys.seen ? `as of turn ${sys.seen}` : 'never seen by you');
const some = (n: number | undefined, one: string) => (n ? `, ${plural(n, one)}` : '');
/** The missile bases of a colony of others that a census counted. */
export const basesText = (c: Json) => some(c.missile_bases, 'missile base') + some(c.adv_missile_bases, 'advanced missile base');
/** What I know of one other player, added up. */
export function statText(r: Json, turn: number): string {
	return `at least ${plural(r.points, 'point')}: ${plural(r.colonies, 'colony', 'colonies')} at ${plural(r.stars, 'star')}`
		+ (r.counted ? `, ${r.population} million people ${r.counted < r.colonies ? `at the ${r.counted} you could count` : 'in all'}` : '')
		+ (r.oldest < turn ? `; the oldest report is from ${r.oldest ? `turn ${r.oldest}` : 'before your time'}` : '');
}

export function planetText(p: Json): string {
	return `${PLANET[p.type]}, up to ${p.capacity} million${p.bonus ? ` (+${p.bonus} for you)` : ''}${p.mineral_rich ? ', mineral-rich' : ''}`
		+ (p.settle_as === null ? ' · you cannot settle it' : p.settle_as && p.settle_as !== p.type ? ` · counts as ${PLANET[p.settle_as]} for you` : '');
}

/** A sentence of a turn's report, and whether it tells of a loss of mine: ships or a colony, or something smaller. */
export interface ReportItem { text: string; loss: 'great' | 'small' | null }
export interface Losses { ships: string[]; colonies: string[]; small: string[] }

/** Names and places for one player's view of a game. */
export class Words {
	constructor(public v: Json) {}
	sideName(pid: string): string {
		if (pid === 'neutral') return 'Neutral';
		return (this.v.players.find((p: Json) => p.id === pid) || {}).side_name || pid;
	}
	fleetOf(id: string): Json {
		return this.v.fleets.find((f: Json) => f.id === id);
	}
	fleetName(id: string): string {
		return this.fleetOf(id)?.name ?? id;
	}
	placeOf(f: Json): string {
		return f.at ? placeStar(f.at) : coord(f.pos || this.v.me.entry);
	}
	fleetStatus(f: Json): string {
		const nm = `Fleet '${f.name}'`;
		if (f.jump && f.pos && !f.route?.length) return `${nm} at ${this.placeOf(f)} waiting to go through`;
		if (!f.pos) return `${nm} waiting to enter at ${coord(this.v.me.entry)}` + (f.destination ? ` for ${placeDest(f.destination)}` : '');
		if (f.at) return f.destination ? `${nm} at ${placeStar(f.at)} heading for ${placeDest(f.destination)}` : `${nm} at ${placeStar(f.at)}`;
		const to = f.destination ? placeDest(f.destination) : f.route?.length ? coord(f.route[f.route.length - 1]) : null;
		return to ? `${nm} at ${coord(f.pos)} in transit to ${to}` : `${nm} at ${coord(f.pos)}`;
	}
	/** This turn's orders for a fleet, in a few words each (for its closed card). */
	fleetPlan(f: Json, o: Pick<Orders, 'moves' | 'debarks' | 'capital' | 'fstand' | 'previews' | 'stays'> & { trades?: Record<string, string[]>; jumps?: Record<string, Jump>; dispel?: Record<string, boolean>; unfold?: Record<string, boolean>; lines?: Record<string, Line>; lays?: Record<string, Lay[]> }): string[] {
		const out: string[] = [], to = o.moves[f.id], n = o.previews[f.id]?.stops.length;
		const route = o.trades?.[f.id] ?? (f.id in o.moves ? null : f.trade?.stops);
		if (f.prize) out.push(`takes captured traders home${f.destination ? ` to ${placeDest(f.destination)}` : ''}`);
		const j = o.jumps?.[f.id] ?? (f.id in o.moves ? null : f.jump);
		if (j) out.push(this.jumpText(j));
		if (route) out.push(`trades between ${placeStar(route[0])} and ${placeStar(route[1])}`);
		if (to) out.push(`→ ${placeDest(to)}${n ? ` (${n} turn${n > 1 ? 's' : ''})` : ''}`);
		else if (to === null) out.push('holds');
		else if (!f.destination && !f.route?.length && o.stays(f)) out.push('stays here');
		for (const d of o.debarks[f.id] ?? []) out.push(`lands ${d.count} on ${d.planet != null ? `planet ${d.planet + 1}` : d.want === 'habitat' ? 'the new habitat' : `the best ${d.want === 'any' ? '' : (d.want ?? '').replace('_', '-') + ' '}planet`}`);
		for (const c of o.capital) if (c.fleet_id === f.id) out.push(c.type === 'load_capital' ? 'loads the capital' : `lands the capital on planet ${c.planet + 1}`);
		if (o.lines?.[f.id] || (f.line && !(f.id in o.moves) && !o.jumps?.[f.id])) out.push('lays a line of buoys');
		const left = (o.lays?.[f.id] ?? []).reduce((n, l) => n + l.count, 0);
		if (left) out.push(`leaves ${plural(left, 'buoy')}`);
		if (o.unfold?.[f.id]) out.push('unfolds a habitat');
		if (o.dispel?.[f.id]) out.push('ends');
		if (o.fstand[f.id]) out.push('own standing orders');
		return out;
	}
	/** Is this fleet told what to do: an order this turn, to stay, or still on its way? (Standing orders only say how it fights.)
	 *  One that lands only some of its transports still waits to hear about the others. */
	hasOrders(f: Json, o: Pick<Orders, 'moves' | 'debarks' | 'capital' | 'stays'> & { trades?: Record<string, string[]>; jumps?: Record<string, Jump>; dispel?: Record<string, boolean>; unfold?: Record<string, boolean>; lines?: Record<string, Line> }): boolean {
		const landing = (o.debarks[f.id] ?? []).reduce((n, d) => n + d.count, 0), carried = aboard(f);
		return !!f.prize || !!o.dispel?.[f.id] || !!o.unfold?.[f.id] || f.id in o.moves || !!o.jumps?.[f.id] || !!o.lines?.[f.id] || !!f.line || !!f.jump || !!o.trades?.[f.id] || (landing > 0 && landing >= carried) || o.capital.some((c) => c.fleet_id === f.id) || !!f.destination || !!f.route?.length || o.stays(f);
	}
	/** Fleets that could be given an order now and have none: one in open space takes none without Unlimited Ship Communication. */
	idle(fleets: Json[], o: Pick<Orders, 'moves' | 'debarks' | 'capital' | 'stays'> & { trades?: Record<string, string[]>; jumps?: Record<string, Jump>; dispel?: Record<string, boolean>; unfold?: Record<string, boolean> }): Json[] {
		return fleets.filter((f) => (f.at || !f.pos || (this.v.passages && !f.route?.length) || this.v.me.techs?.includes('unlimited_ship_communication')) && !this.hasOrders(f, o));
	}
	/** "through wormhole Ember to 'Sirius'" */
	jumpText(j: Jump): string {
		if (j.way === 'gate') return `through the gate at ${placeStar(j.start!)} to ${placeStar(String(j.to))}`;
		const w = (this.v.passages?.wormholes || []).find((x: Json) => x.id === j.way), e = w?.ends[j.to as number] as End | null;
		return `through wormhole ${w?.name ?? '?'}${e ? ` to ${e.star ? placeStar(e.star) : coord(e.pos)}` : ''}`;
	}
	prodTag(c: Json): { text: string; due: boolean } {
		if (c.next_production == null) return { text: 'no more production', due: false };
		if (c.due_now) return { text: 'produces at the end of this turn', due: true };
		return { text: `settled turn ${c.founded_turn} · produces after turn ${c.next_production} (in ${c.next_production - this.v.turn + 1} turns)`, due: false };
	}
	colonyLine(c: Json): string {
		const bases = c.missile_bases + c.adv_missile_bases + (c.mega_missile_bases || 0);
		return `${c.population} of ${c.capacity} million · ${c.factories} factories · ${bases} missile bases${c.shield ? ' · shielded' : ''}${devices(c).replaceAll(', ', ' · ')}`;
	}

	disasterLine(e: Json): string {
		const where = `'${e.star}'` + (e.planet != null ? ` planet ${e.planet + 1}` : ''), whose = e.owner && e.owner !== this.v.me.id ? ` (${this.sideName(e.owner)})` : '';
		if (e.kind === 'plague') return `A level ${e.level} plague ${({ ships: 'came with ships', returned: 'came back' } as Json)[e.how] || 'broke out'} at ${where}${whose}; it lasts ${e.turns} turn(s).`;
		if (e.kind === 'flare') {
			const cols = e.colonies.filter((c: Json) => c.killed).map((c: Json) => `planet ${c.planet + 1} lost ${c.killed} million`);
			const ships = Object.entries(e.ships).map(([o, t]) => `${this.sideName(o)} lost ${shipsText(t as Record<string, number>)}`);
			return `A massive solar flare struck ${where}: ${[...cols, ...ships].join('; ') || 'no harm done'}.`;
		}
		const what = e.kind === 'meteor' ? 'Meteor' : 'Asteroid';
		if (e.stopped_by) return `${what} impact at ${where}${whose} stopped by the ${e.stopped_by}.`;
		return `${what} impact at ${where}${whose}: ${e.killed} million died, ${e.factories} factories${e.bases ? `, ${e.bases} missile bases` : ''} destroyed${e.shield_halved ? ' (the shield halved it)' : ''}.`;
	}

	/** One turn's events as sentences: one line per fleet for movement, names and places instead of grid labels. */
	reportLines(events: Json[]): string[] {
		return this.reportItems(events).map((x) => x.text);
	}
	/** What I lost in these events, in words: ships by star, colonies, and smaller things. */
	losses(events: Json[]): Losses {
		const ships = new Map<string, Record<string, number>>(), colonies = new Map<string, string>(), small: string[] = [];
		for (const e of events) {
			const l = lossOf(e, this.v.me.id), spot = `'${e.star}'` + (e.planet != null ? ` planet ${e.planet + 1}` : '');
			if (!l) continue;
			for (const [s, how] of [[l.ships, ''], [l.taken, ', captured']] as const) if (s) ships.set(`${placeStar(e.star)}${how}`, addShips(ships.get(`${placeStar(e.star)}${how}`) ?? {}, s));
			if (l.colony) {
				const by = l.colony.by ? ` by ${this.sideName(l.colony.by)}` : '', killer = events.find((x) => x.type === 'ravaged' && x.star === e.star && x.planet === e.planet && !x.population)?.by;
				const what = { conquered: `conquered${by}`, won: `its people were won over${by}`, collapsed: `collapsed, ${l.colony.left ? `${l.colony.left} million are left` : 'nobody is left'}`,
					plague: 'the plague killed everyone', gone: killer ? `everyone was killed by ${this.sideName(killer)}` : 'nobody is left',
					left: `you no longer hold it, and it is ${l.colony.by === 'neutral' ? 'neutral' : this.sideName(l.colony.by ?? '') + "'s"} again`, taken: `you no longer hold it, ${l.colony.by ? this.sideName(l.colony.by) : 'somebody else'} does`, empty: 'you held it, and nobody is left' }[l.colony.how];
				if (l.colony.how !== 'gone' || !colonies.get(spot)?.startsWith('collapsed')) colonies.set(spot, what);
			}
			if (l.empire) colonies.set('Your empire', 'it has fallen');
			if (l.heldBy) small.push(`your occupied colony at ${spot} is held by ${this.sideName(l.heldBy)} now`);
			const bits = [l.people && `${l.people} million people`, l.factories && plural(l.factories, 'factory', 'factories'), l.bases && plural(l.bases, 'missile base'), l.swarm && `${plural(l.swarm, 'part')} of the swarm`].filter(Boolean);
			if (bits.length) small.push(`${bits.join(', ')} at ${spot}`);
			if (l.buoys) small.push(`${plural(l.buoys, 'sensor buoy')} at ${spots(e.at)}`);
		}
		return { ships: [...ships].map(([where, s]) => `${shipsText(s)} at ${where}`), colonies: [...colonies].map(([spot, what]) => (spot[0] === "'" ? `Colony at ${spot}: ${what}` : `${spot}: ${what}`)), small };
	}
	/** The same sentences as `reportLines`, each with whether it tells of a loss of mine. */
	reportItems(events: Json[]): ReportItem[] {
		const told: ReportItem[] = [];
		const lines: string[] = [], moved = new Map<string, Json>(), done = new Set<string>(), me = this.v.me.id, side = (p: string) => this.sideName(p);
		const at = (e: Json) => `'${e.star}' planet ${e.planet + 1}`;
		for (const e of events) if (e.type === 'move') moved.set(e.fleet, e);
		for (const e of events) {
			switch (e.type) {
				case 'arrived': lines.push(`Fleet '${e.name}' arrived at ${placeStar(e.star)}.`); done.add(e.fleet); break;
				case 'stopped': if (e.reason === 'well') { lines.push(`Fleet '${e.name}' was held for the rest of the turn by the gravity well of ${side(e.by)} at ${placeStar(e.star)}.`); done.add(e.fleet); break; }
					lines.push(`Fleet '${e.name}' stopped${e.star ? ' at ' + placeStar(e.star) : ''}${e.reason === 'enemy' ? ': enemy ships are there' : e.reason === 'range' ? ': it would leave command range' : ''}.`); done.add(e.fleet); break;
				case 'explored': lines.push(`Explored '${e.star}': ` + (e.planets.length ? e.planets.map(planetText).join('; ') : 'no planets')
					+ (e.lost && Object.keys(e.lost).length ? ` (lost ${Object.entries(e.lost).map(([k, n]) => n + ' ' + nice(k)).join(', ')})` : '') + '.'); break;
				case 'exploration_failed': lines.push(`The ships at ${placeStar(e.star)} were lost exploring; nothing was learned.`); break;
				case 'player_left': lines.push(e.player === me ? `You ${e.how === 'resigned' ? 'resigned' : 'were removed for missing the time limit'}.`
					: `${side(e.player)} ${e.how === 'resigned' ? 'resigned' : 'was removed for missing the time limit'}; ${({ ai: 'an AI now plays their empire', freeze: 'their empire is frozen', remove: 'their empire is gone' } as Json)[e.policy]}.`); break;
				case 'turn_skipped': lines.push(e.player === me ? 'You missed the time limit: your turn was played without orders (your standing orders still acted).'
					: `${side(e.player)} missed the time limit: their turn was played without orders.`); break;
				case 'player_back': lines.push(e.player === me ? 'You are back in the game.' : `${side(e.player)} is back in the game.`); break;
				case 'game_over': {
					const T = this.v.result?.table || [];
					const w = (e.winners || []).map((x: string) => (T.find((r: Json) => r.player === x) || {}).name || side(x));
					lines.push(`The game is over: ${WHY[e.reason] || 'it ended'}${w.length ? `; ${w.join(' and ')} ${w.length > 1 ? 'share the win' : 'won'}` : ''}. See the standings at the top.`); break;
				}
				case 'player_eliminated':
					if (e.how === 'capital') {
						const why = ({ conquered: `was conquered${e.by ? ' by ' + side(e.by) : ''}`, wiped_out: 'was wiped out', carrier_destroyed: 'was lost with the fleet carrying it' } as Json)[e.why] || 'fell';
						lines.push(e.player === me ? `Your capital ${why}. Your empire has fallen; its colonies and ships are neutral now.` : `${side(e.player)}'s capital ${why}; that empire has fallen and its colonies and ships are neutral.`);
						break;
					}
					lines.push(e.player === me ? 'Your empire was eliminated: no fleets and no colonies are left.' : `${side(e.player)} was eliminated.`); break;
				case 'capital_loaded': lines.push(`Your capital left '${e.star}' on fleet '${e.name}'.`); break;
				case 'capital_landed': lines.push(`Your capital is now at ${at(e)}.`); break;
				case 'capital_failed': lines.push(`The capital did not land: ${e.reason}.`); break;
				case 'guards_replenished': lines.push(`The ${e.star} guards are back to full strength (${e.restored} restored).`); break;
				case 'guards_defeated': lines.push(`The ${e.star} guards have fallen to ${e.by.map((x: string) => (x === me ? 'you' : side(x))).join(' and ')}.`); break;
				case 'contact': lines.push(`First contact with ${side(e.other)}${e.star ? ` at '${e.star}'` : ''}. Their name and color now show; you can rename them for yourself in Players.`); break;
				case 'sighting': lines.push(`Ships of ${side(e.fleet_owner)} (${seenText(e)}) were seen at '${e.star}'.`); break;
				case 'buoy_report': {
					const whose = e.fleet_owner ? side(e.fleet_owner) : 'somebody you cannot tell', way = `fly from ${coord(e.from)} to ${coord(e.to)}`;
					lines.push(e.cloaked ? `Your sensor buoys noticed ${plural(e.cloaked, 'cloaked ship')} of ${whose} ${way}.` : `Your sensor buoys saw ships of ${whose} (${seenText(e)}) ${way}.`);
					break;
				}
				case 'buoy_laid': lines.push(`Fleet '${e.name}' left ${plural(e.at.length, 'sensor buoy')} at ${spots(e.at)}.`); break;
				case 'buoy_ended': lines.push(`${plural(e.at.length, 'sensor buoy')} of yours ${e.at.length > 1 ? 'have' : 'has'} worn out, at ${spots(e.at)}.`); break;
				case 'buoy_silent': lines.push(`${plural(e.at.length, 'sensor buoy')} of yours ${e.at.length > 1 ? 'have' : 'has'} gone silent, at ${spots(e.at)}.`); break;
				case 'buoy_shot': lines.push(`Fleet '${e.name}' found ${plural(e.at.length, 'sensor buoy')} at ${spots(e.at)} and destroyed ${e.at.length > 1 ? 'them' : 'it'}.`); break;
				case 'overheard': {
					const did = [...(shipCount(e.ships) ? [`built ${Object.entries(e.ships).map(([k, n]) => n + ' ' + nice(k)).join(', ')}`] : []), ...(shipCount(e.research) ? [`paid ${Object.entries(e.research).map(([k, n]) => n + ' EDP for ' + nice(k)).join(', ')}`] : [])];
					const got = Object.entries(e.shared as Record<string, number>).map(([k, n]) => `${n} EDP toward ${nice(k)}`).join(', ');
					lines.push(`Your people at ${at(e)} report that ${side(e.by)} ${did.join(' and ')} there.${got ? ` What they passed on is worth ${got}.` : ''}${e.acquired.length ? ` You have ${e.acquired.map(nice).join(', ')} now.` : ''}`);
					break;
				}
				case 'production': lines.push(`Production at ${at(e)}: growth +${e.growth}, ${e.ip} EDP, spent ${e.spent}`
					+ (e.emigrated ? `, ${e.emigrated} million emigrated (+${e.bonus} bonus)` : '')
					+ (Object.keys(e.built || {}).length ? `, built ${Object.entries(e.built).map(([k, n]) => n + ' ' + nice(k.replace('_cet', ''))).join(', ')}` : '')
					+ (Object.keys(e.installed || {}).length ? `, installed ${Object.entries(e.installed).map(([k, n]) => n + ' ' + nice(k)).join(', ')}` : '')
					+ (e.buoys ? `, ${plural(e.buoys, 'sensor buoy')}` : '') + (e.watch ? `, ${e.watch} EDP for counter-intelligence` : '') + (e.lost_ip ? `, ${e.lost_ip} EDP lost` : '') + (e.died && !e.collapsed ? `, ${e.died} million died of overcrowding` : '') + '.'
					+ (e.collapsed ? ` The colony was so overcrowded that it collapsed: ${e.died} million died, ${e.population ? `${e.population} million are left` : 'nobody is left'}.` : '')); break;
				case 'swarm': lines.push(`${e.paid} EDP put into the swarm of ${at(e)}${e.new ? `: ${swarmText(e.pieces)} now` : ` (${e.put} toward the next part)`}.`); break;
				case 'habitat_unfolded': lines.push(`A habitat ship became an orbital habitat at ${at(e)}: room for 20 million people.`); break;
				case 'habitat_failed': lines.push(`Fleet '${e.name}' could not unfold its habitat ship${e.star ? ` at ${placeStar(e.star)}` : ''}: ${e.reason}.`); break;
				case 'swarm_broken': lines.push(`${e.why === 'siege' ? 'The attack' : 'The flare'} broke a part of the swarm at ${at(e)}${e.owner === me ? '' : ` (${side(e.owner)})`}; ${e.left} left.`); break;
				case 'assimilation': {
					const mine = e.by === me, left = plural(e.left ?? 0, 'more turn');
					lines.push(e.how === 'done' ? (mine ? `The people of ${at(e)} have been won over: the colony is yours for good.` : `${side(e.by)} has won over the people of ${at(e)}: the colony is lost.`)
						: e.how === 'stopped' ? (mine ? `You no longer try to win over the people of ${at(e)}.` : `${side(e.by)} no longer tries to win over the people of ${at(e)}.`)
						: e.how === 'again' ? `Warships at ${at(e)}: winning over its people starts again (${left}).`
						: mine ? `The people of ${at(e)} are being won over: ${left}.` : `${side(e.by)} is winning over the people of ${at(e)}: ${left}.`);
					break;
				}
				case 'assimilation_failed': lines.push(`Winning over the people of ${at(e)} did not begin: you do not hold that colony.`); break;
				case 'illusion': {
					const mine = e.owner === me, what = e.ships ? `fleet of ${Object.entries(e.ships).map(([k, n]) => n + ' ' + nice(k)).join(', ')} at ${placeStar(e.star)}` : `colony at ${at(e)}`;
					lines.push(mine ? `Your illusion of a ${what} has ended: ${e.how === 'settled' ? 'somebody really lives there' : e.how === 'stood' ? 'it stood there and did nothing' : 'it was attacked'}.`
						: `The ${what} was an illusion made by ${side(e.owner)}. Nothing was ever there.`);
					break;
				}
				case 'mask_fell': lines.push(`${at(e)} could not pay for its mask: others see it as it is now.`); break;
				case 'star_dimmed': lines.push(`The star ${placeStar(e.star)} has gone dim: a complete swarm surrounds it.`); break;
				case 'swarm_cut': lines.push(`${e.by === me ? 'Your ships' : `Ships of ${side(e.by)}`} cut down ${plural(e.destroyed, 'part')} of the swarm at ${at(e)}; ${e.left} left.`); break;
				case 'swarm_cut_failed': lines.push(`Cutting down the swarm at ${at(e)} did not happen: ${e.reason}.`); break;
				case 'terraforming': lines.push(`${e.paid} EDP put into terraforming ${at(e)} (${e.put} in all).`); break;
				case 'terraformed': lines.push(`Terraforming is done: ${at(e)} was ${PLANET[e.was]} and is ${PLANET[e.now]} now.`); break;
				case 'trade_sold': lines.push(`Your traders sold ${e.count} ${e.cargo} at ${at(e)}${e.owner !== me ? ` (${side(e.owner)})` : ''} for ${e.paid} EDP.`); break;
				case 'market_visited': {
					const did = [...(shipCount(e.sold) ? [`sold ${cargoText(e.sold)}`] : []), ...(shipCount(e.bought) ? [`bought ${cargoText(e.bought)}`] : [])];
					lines.push(`Traders of ${side(e.by)} ${did.join(' and ')} at ${at(e)}.${e.duty ? ` You earned ${e.duty} EDP.` : ''}`);
					break;
				}
				case 'traders_chased': {
					const mine = e.owner === me, took = Object.entries(e.taken as Record<string, Record<string, number>>).map(([p, s]) => `${shipsText(s)} captured by ${p === me ? 'you' : side(p)}`);
					const parts = [...(shipCount(e.fled) ? [`${shipsText(e.fled)} ${e.scattered ? 'scattered' : 'fled'}`] : []), ...took, ...(shipCount(e.lost) ? [`${shipsText(e.lost)} destroyed`] : [])];
					const all = [e.fled, e.lost, ...Object.values(e.taken)].flatMap((s) => Object.keys(s as Json)), who = all.every((t) => t.startsWith('trader_')) ? 'traders' : all.some((t) => t.startsWith('trader_')) ? 'traders and transports' : 'transports';
					lines.push(`${mine ? `Your ${who}` : `${who[0].toUpperCase()}${who.slice(1)} of ${side(e.owner)}`} ran into enemy warships at ${placeStar(e.star)}: ${parts.join(', ')}.`); break;
				}
				case 'prize_home': lines.push(`Captured traders came home: ${shipsText(e.ships)} of ${side(e.of)} arrived at ${placeStar(e.star)} and ${shipCount(e.ships) === 1 ? 'is' : 'are'} yours${e.money ? `, with ${e.money} EDP` : ''}.`); break;
				case 'caught_in_well': lines.push(`Your gravity well at ${placeStar(e.star)} stopped ships of ${side(e.fleet_owner)} (${seenText(e)}).`); break;
				case 'jumped': lines.push(`Fleet '${e.name}' went through ${e.way === 'gate' ? 'the gate' : 'the wormhole'} and came out at ${e.at ? placeStar(e.at) : coord(e.to)}.`); done.add(e.fleet); break;
				case 'jump_waits': lines.push(`Fleet '${e.name}' waits: the way through is closed until turn ${e.until}.`); break;
				case 'jump_failed': lines.push(`Fleet '${e.name}' could not go through: ${e.reason}.`); break;
				case 'passage_found': lines.push(`Found ${e.loose ? 'an unstable wormhole' : e.loose === false ? 'a stable wormhole' : 'a wormhole'}, ${e.name}, at ${e.ends.map((x: End) => (x.star ? placeStar(x.star) : coord(x.pos))).join(' and ')}${e.leads ? '' : '. Nobody of yours knows where it leads'}.`); break;
				case 'archive_found': lines.push(`Your settlers at ${placeStar(e.star)} read the archive in the ruins: ${e.points} EDP toward ${nice(e.tech)}.`); break;
				case 'market_rule': lines.push(e.by === me ? `Traders of ${side(e.to)} may ${e.open ? 'trade at your colonies again' : 'no longer trade at your colonies'}.` : `${side(e.by)} ${e.open ? 'lets your traders in again' : 'no longer lets your traders trade at their colonies'}.`); break;
				case 'traders_turned_back': lines.push(`Your traders are not let in at ${placeStar(e.star)} any more${e.to ? ` and go to ${placeStar(e.to)}` : ''}.`); break;
				case 'trade_stopped': lines.push(`Your traders at ${placeStar(e.star)} gave up their route: ${e.reason}.`); break;
				case 'plague_project': lines.push(e.worked ? `Your scientists made a plague: ${plagueText(e)}. A fleet at a star where they live can release it.`
					: `The project for a plague against ${SPECIES[e.against] || e.against} failed this time.`); break;
				case 'plague_released': lines.push(`You released a plague at ${at(e)}${e.delay ? `; it should break out in about ${e.delay} turns` : ''}.`); break;
				case 'plague_kept': lines.push(`The plague was not released at ${at(e)}: ${e.reason}. You still have it.`); break;
				case 'scouts_sent_away': {
					const lost = e.lost ? `; ${plural(e.lost, 'scout')} shot down` : '';
					lines.push(e.owner === me ? `Your colony at ${at(e)} turned away the scouts of ${side(e.visitor)}${lost}.` : `${side(e.owner)} did not let your scouts land at ${at(e)}${lost}${e.left ? '; they had to leave' : ''}.`); break;
				}
				case 'people_lost': lines.push(`${e.count} million people went down with their transports at '${e.star}'.`); break;
				case 'charts_traded': if (e.news?.length) lines.push(`${side(e.by)} had newer reports of ${stars(e.news)} (at '${e.star}').`); if (e.stars.length) lines.push(e.guest ? `The colony of ${side(e.by)} at '${e.star}' told your crew about ${stars(e.stars)}.` : `Visitors from ${side(e.by)} told your colony at '${e.star}' about ${stars(e.stars)}.`); break;
				case 'quarantine': lines.push(`Fleet '${e.name}' stays at '${e.star}': your colony there is in quarantine.`); break;
				case 'research': if (isProject(e.tech) && e.acquired) break;
					lines.push(`Research ${nice(e.tech)}: ${e.paid}/${e.cost} EDP` + (e.acquired ? ' - acquired!' : '.')); break;
				case 'order_rejected': lines.push(`Order rejected: ${e.reason}.`); break;
				case 'ravaged': lines.push(e.by === me ? `Your ships killed ${e.killed} million people at ${at(e)}${e.killed < e.asked ? ` (you asked for ${e.asked})` : ''}; ${e.population} million left.`
					: `${side(e.by)} killed ${e.killed} million of your people at ${at(e)}; ${e.population} million left.`); break;
				case 'factories_destroyed': lines.push(e.by === me ? `Your ships destroyed ${e.destroyed} factories at ${at(e)}; ${e.factories} left.`
					: `${side(e.by)} destroyed ${e.destroyed} of your factories at ${at(e)}; ${e.factories} left.`); break;
				case 'factories_failed': lines.push(`Factory destruction at ${at(e)} did not happen: ${e.reason}.`); break;
				case 'ravage_failed': lines.push(`Ravage at ${at(e)} did not happen: ${e.reason}.`); break;
				case 'debarked': lines.push(`Fleet '${e.name}' landed ${e.count} million colonists at '${e.star}' (planet ${e.planet + 1}); ${e.new_colony ? 'new colony' : 'colony now'} ${e.population} million.`); break;
				case 'debark_failed': lines.push(`Fleet '${e.name}' could not colonize: ${e.reason}.`); break;
				case 'colony_attack': lines.push(`Colony attack at '${e.star}': ${side(e.attacker)} against ${side(e.owner)} - ${e.outcome.replace('_', ' ')}.`); break;
				case 'battle': {
					const tot: Record<string, Record<string, number>> = {};
					for (const r of e.rounds) for (const [o, t] of Object.entries(r.destroyed as Json)) for (const [k, n] of Object.entries(t as Json)) {
						tot[o] = tot[o] || {};
						tot[o][k] = (tot[o][k] || 0) + (n as number);
					}
					const lost = Object.entries(tot).map(([o, t]) => side(o) + ' lost ' + Object.entries(t).map(([k, n]) => n + ' ' + nice(k)).join(', ')).join('; ');
					const wd = e.withdrew.map((w: Json) => side(w.player) + ' withdrew to ' + coord(w.to)).join('; ');
					const sum: Record<string, number> = {}, luck: string[] = [];
					for (const r of e.rounds) {
						for (const [o, n] of Object.entries(r.damage || {})) sum[o] = (sum[o] || 0) + (n as number);
						for (const [o, t] of Object.entries(r.lucky || {})) for (const [k, n] of Object.entries(t as Json)) luck.push(`A lucky hit destroyed ${n} ${nice(k)} of ${side(o)}`);
					}
					const hurt = Object.entries(sum).map(([o, n]) => `${side(o)} took ${plural(n, 'point')} of damage`).join('; ');
					lines.push(`Battle at '${e.star}': ${e.rounds.length} round(s). ${lost || 'no losses'}${hurt ? '. ' + hurt : ''}${luck.length ? '. ' + luck.join('. ') : ''}${wd ? '. ' + wd : ''}.`);
					if (e.rounds.some((r: Json) => r.damage)) for (const r of e.rounds) {
						const bits = Object.keys({ ...r.damage, ...r.destroyed }).map((o) => `${side(o)} ${plural(r.damage?.[o] || 0, 'point')}${r.destroyed[o] ? ', lost ' + Object.entries(r.destroyed[o]).map(([k, n]) => n + ' ' + nice(k)).join(', ') : ''}`);
						lines.push(`· Round ${r.round}: ${bits.join('; ') || 'nobody was hurt'}.`);
					}
					break;
				}
				case 'colony_conquered': case 'colony_reverted': case 'overpopulation': case 'colony_abandoned':
					lines.push(`${e.type.replace('_', ' ')} at '${e.star}'${e.lost ? ': ' + e.lost + ' million died' : ''}${e.cause === 'plague' ? ' (the plague killed everyone)' : ''}.`); break;
				case 'hold_lost': lines.push(`You no longer hold the colony at ${at(e)}: ${e.how === 'taken' ? `${e.by ? side(e.by) : 'somebody else'} holds it now` : e.how === 'empty' ? 'nobody is left there' : `no warship of yours is there any more, and it is ${e.owner === 'neutral' ? 'neutral' : side(e.owner) + "'s"} again`}.`); break;
				case 'disaster': lines.push(this.disasterLine(e)); break;
				case 'plague': lines.push(`Plague (level ${e.level}) at ${at(e)}${e.owner !== me ? ' (' + side(e.owner) + ')' : ''}: ${e.killed} million died, ${e.population} left${e.cured ? '; it is over' : e.population > 0 ? `; ${e.left} more turn(s)` : ''}.`); break;
			}
			const l = lossOf(e, me);
			lines.splice(0).forEach((text, i) => told.push({ text, loss: !l || i ? null : great(l) ? 'great' : 'small' }));      // (a battle's rounds follow its first line)
		}
		for (const [fid, e] of moved) if (!done.has(fid)) told.unshift({ text: `Fleet '${e.name}' moved to ${e.at ? placeStar(e.at) : coord(e.to)}.`, loss: null });
		return told;
	}
}

// ---- standing orders ----
export const TARGET_TEXT: Record<string, string> = { spread: 'spread fire over the enemy', strongest: 'aim at their strongest ships', weakest: 'aim at their weakest ships' };
/** How each warship divides its shots, and what its defense stops (combat by points). */
export const OFFENSE: Record<string, string> = { enough: 'fire enough to destroy one, then at the next', concentrate: 'fire everything at one ship', divide: 'divide fire evenly over all' };
export const DEFENSE: Record<string, string> = { any: 'stop hits as they come', even: 'divided evenly among those who fire', strongest: 'all against the strongest attacker' };
/** "cruiser: 8 of 13 points left (6 offense, 2 defense)" for each damaged ship of a fleet of mine. */
export const damageLines = (d: Record<string, Json[]> | undefined): string[] =>
	Object.entries(d || {}).flatMap(([t, all]) => all.map((x) => `${nice(t)}: ${x.left} of ${x.full} points left (${x.offense} offense, ${x.defense} defense)`));
export const withdrawText = (w: Json) => (w.mode === 'never' ? 'never withdraw' : w.mode === 'rounds' ? `withdraw after ${w.n} round${w.n > 1 ? 's' : ''}` : `withdraw when outgunned ${w.ratio} to 1`);
export const attackText = (c: Json) => (!c.attack ? 'do not attack colonies' : c.stop_after ? `attack colonies, call it off after ${c.stop_after} round${c.stop_after > 1 ? 's' : ''}` : 'attack colonies until they fall');
/** "the stars A, B and C" */
function stars(l: string[]): string {
	return (l.length > 1 ? 'the stars ' : 'the star ') + l.map((s) => `'${s}'`).join(', ').replace(/, ([^,]*)$/, ' and $1');
}
export const PRIZES: Record<string, string> = { fire: 'fire at them', capture: 'make them heave to, and escort them home' };
export const FLEE: Record<string, string> = { together: 'stay together', scatter: 'scatter in different directions' };
export const CLOAK: Record<string, string> = { off: 'not cloaked', on: 'cloaked where possible' };
/** Deception: how fleets look to others. */
export const SIGNALS: Record<string, string> = { as_is: 'look as they are', stronger: 'look twice as big', weaker: 'look half as big' };
export const VISITORS: Record<string, string> = { welcome: 'let scouts of others land', forbid: 'forbid scouts to land', fire: 'forbid scouts to land and shoot at them' };
export function standingSummary(x: Json): string {
	return Object.entries(x).filter(([k]) => !['destroy_factories', 'visitors', 'quarantine'].includes(k))
		.map(([k, v]) => (k === 'targeting' ? TARGET_TEXT[v as string] : k === 'offense' ? OFFENSE[v as string] : k === 'defense' ? `defense: ${DEFENSE[v as string]}` : k === 'prizes' ? `enemy traders: ${PRIZES[v as string]}` : k === 'flee' ? `when outnumbered, unarmed ships ${FLEE[v as string]}` : k === 'cloak' ? CLOAK[v as string] : k === 'signals' ? SIGNALS[v as string] : k === 'course' || k === 'origin' ? `forecasts show ${v ? `it ${k === 'course' ? 'going to' : 'coming from'} ${placeStar(v as string)}` : 'nothing'}` : k === 'withdraw' ? withdrawText(v) : attackText(v))).join('; ');
}
