import { describe, expect, it } from 'vitest';
import { aboard, cargoText, holdOf, isTrader, marketText, nice, worksText, Words, attackText, coord, plural, standingSummary, withdrawText, placeDest, planetText, shipsText, shipCount } from './text.ts';

const view = {
	turn: 5,
	me: { id: 'p1', entry: [13, -9.5] },
	players: [{ id: 'p1', side_name: 'Bwbach' }, { id: 'p2', side_name: 'Alp' }],
	fleets: [{ id: 'p1-f1', name: 'Scouts', mine: true }],
	result: null
};
const w = new Words(view);

describe('trade and terraforming', () => {
	it('names traders and what they carry', () => {
		expect(nice('trader_large')).toBe('large trader');
		expect(isTrader({ ships: { trader_small: 2 } })).toBe(true);
		expect(isTrader({ ships: { trader_small: 2, corvette: 1 } })).toBe(false);
		expect(holdOf({ trader_small: 2, trader_medium: 1 })).toBe(12);
		expect(cargoText({ food: 3, goods: 1 })).toBe('3 food, 1 goods');
	});
	it('tells what a market sells and buys', () => {
		const own = { prices: { food: 2, metals: 0, goods: 2 }, makes: { food: 0, metals: 4, goods: 0 }, takes: 5, purse: 7 };
		expect(marketText(own)).toBe('has 4 metals to sell; buys food for 2, goods for 2 (up to 5 of each), every 4 turns; 7 EDP earned by trade is waiting');
		expect(marketText({ ...own, makes: {}, takes: 0, purse: 0 })).toBe('has nothing to sell; buys nothing, every 4 turns');
		expect(marketText({ prices: { food: 2 }, exotic: true })).toBe('buys food for 2 (exotic: from 2 less to 3 more)');
		expect(marketText({ prices: { food: 0 }, exotic: true })).toBe('buys nothing you can bring');
	});
	it('tells how a planet changes', () => {
		expect(worksText({ to: 'terran', put: 10, left: 1 })).toBe('becomes terran in 1 turn (10 EDP put in)');
	});
	it('a trader on its route has its orders', () => {
		const f = { id: 't', at: 'Vega', ships: { trader_small: 1 }, destination: null }, o = { moves: {}, debarks: {}, capital: [], fstand: {}, previews: {}, stays: () => false };
		expect(w.hasOrders(f, o)).toBe(false);
		expect(w.hasOrders(f, { ...o, trades: { t: ['Vega', 'Mira'] } })).toBe(true);
		expect(w.fleetPlan(f, { ...o, trades: { t: ['Vega', 'Mira'] } })).toEqual(["trades between 'Vega' and 'Mira'"]);
		expect(w.fleetPlan({ ...f, trade: { stops: ['Vega', 'Mira'] } }, { ...o, moves: { t: null } })).toEqual(['holds']);
	});
	it('tells what became of traders that met warships', () => {
		expect(w.reportLines([
			{ type: 'traders_chased', star: 'Vega', owner: 'p1', fled: { trader_small: 2 }, taken: { p2: { trader_large: 1 } }, lost: { trader_medium: 1 } },
			{ type: 'traders_chased', star: 'Vega', owner: 'p2', fled: {}, taken: { p1: { trader_large: 1 } }, lost: {} },
			{ type: 'traders_chased', star: 'Vega', owner: 'p1', fled: { transport: 2 }, taken: {}, lost: { transport: 1 }, scattered: true },
			{ type: 'traders_chased', star: 'Vega', owner: 'p2', fled: { transport: 2, trader_small: 1 }, taken: {}, lost: {}, scattered: true },
			{ type: 'prize_home', star: 'Mira', of: 'p2', ships: { trader_large: 1 }, money: 4 }
		])).toEqual(["Your traders ran into enemy warships at 'Vega': 2 small trader fled, 1 large trader captured by Alp, 1 medium trader destroyed.",
			"Traders of Alp ran into enemy warships at 'Vega': 1 large trader captured by you.",
			"Your transports ran into enemy warships at 'Vega': 2 transport scattered, 1 transport destroyed.", "Traders and transports of Alp ran into enemy warships at 'Vega': 2 transport, 1 small trader scattered.",
			"Captured traders came home: 1 large trader of Alp arrived at 'Mira' and is yours, with 4 EDP."]);
		expect(standingSummary({ flee: 'scatter' })).toBe('when outnumbered, unarmed ships scatter in different directions');
		expect(standingSummary({ prizes: 'capture' })).toBe('enemy traders: make them heave to, and escort them home');
	});
	it('an escort needs no orders', () => {
		const f = { id: 'x', at: 'Vega', ships: { corvette: 1, trader_small: 1 }, destination: 'Mira', prize: { of: 'p2' } }, o = { moves: {}, debarks: {}, capital: [], fstand: {}, previews: {}, stays: () => false };
		expect(w.hasOrders({ ...f, destination: null }, o)).toBe(true);
		expect(w.fleetPlan(f, o)).toEqual(["takes captured traders home to 'Mira'"]);
	});
	it('reports both', () => {
		expect(w.reportLines([
			{ type: 'trade_sold', fleet: 't', star: 'Vega', planet: 0, cargo: 'food', count: 3, paid: 9, owner: 'p2' }, { type: 'trade_sold', fleet: 't', star: 'Mira', planet: 1, cargo: 'goods', count: 1, paid: 2, owner: 'p1' },
			{ type: 'trade_stopped', star: 'Vega', reason: 'off the map' }, { type: 'terraforming', star: 'Mira', planet: 1, paid: 5, put: 15 }, { type: 'terraformed', star: 'Mira', planet: 1, was: 'barren', now: 'sub_terran' }
		])).toEqual(["Your traders sold 3 food at 'Vega' planet 1 (Alp) for 9 EDP.", "Your traders sold 1 goods at 'Mira' planet 2 for 2 EDP.", "Your traders at 'Vega' gave up their route: off the map.",
			"5 EDP put into terraforming 'Mira' planet 2 (15 in all).", "Terraforming is done: 'Mira' planet 2 was barren and is sub-terran now."]);
	});
});

describe('words', () => {
	it('names places, ships and planets', () => {
		expect(coord([-4.33, 7.5])).toBe('(\u22124.3, 7.5)');
		expect(placeDest('Vega')).toBe("'Vega'");
		expect(placeDest([1, 2])).toBe('(1.0, 2.0)');
		expect(placeDest(null)).toBe('?');
		expect(shipsText({ transport_cet: 2, patrol_boat: 1 })).toBe('2 transport, 1 patrol boat');
		expect(shipCount({ scout: 4, corvette: 2 })).toBe(6);
		expect(planetText({ type: 'sub_terran', capacity: 40, bonus: 10, mineral_rich: true })).toBe('sub-terran, up to 40 million (+10 for you), mineral-rich');
		expect(planetText({ type: 'barren', capacity: 10, settle_as: null })).toContain('you cannot settle it');
	});
	it('names sides and fleets', () => {
		expect(w.sideName('p2')).toBe('Alp');
		expect(w.sideName('neutral')).toBe('Neutral');
		expect(w.sideName('p9')).toBe('p9');
		expect(w.fleetName('p1-f1')).toBe('Scouts');
		expect(w.fleetStatus({ name: 'A', pos: null })).toBe("Fleet 'A' waiting to enter at (13.0, \u22129.5)");
		expect(w.fleetStatus({ name: 'A', pos: [1, 1], at: 'Vega', destination: 'Mira' })).toBe("Fleet 'A' at 'Vega' heading for 'Mira'");
		expect(w.fleetStatus({ name: 'A', pos: [1, 1], at: null, route: [[2, 2]] })).toBe("Fleet 'A' at (1.0, 1.0) in transit to (2.0, 2.0)");
	});
	it('says when a colony produces', () => {
		expect(w.prodTag({ next_production: null }).text).toBe('no more production');
		expect(w.prodTag({ next_production: 5, due_now: true }).due).toBe(true);
		expect(w.prodTag({ next_production: 8, founded_turn: 4 }).text).toContain('in 4 turns');
	});
	it('turns events into sentences, moves first', () => {
		const lines = w.reportLines([
			{ type: 'explored', star: 'Vega', planets: [{ type: 'terran', capacity: 60 }] },
			{ type: 'move', fleet: 'f1', name: 'Scouts', at: 'Mira' },
			{ type: 'move', fleet: 'f2', name: 'Big', at: 'Vega' },
			{ type: 'arrived', fleet: 'f2', name: 'Big', star: 'Vega' },
			{ type: 'battle', star: 'Vega', rounds: [{ destroyed: { p2: { scout: 2 } } }, { destroyed: { p2: { scout: 1 } } }], withdrew: [] },
			{ type: 'research', tech: 'speed_3', paid: 15, cost: 15, acquired: true },
			{ type: 'disaster', kind: 'meteor', star: 'Vega', planet: 0, owner: 'p2', killed: 3, factories: 1 },
			{ type: 'nonsense' }
		]);
		expect(lines[0]).toBe("Fleet 'Scouts' moved to 'Mira'.");
		expect(lines).toContain("Fleet 'Big' arrived at 'Vega'.");
		expect(lines).toContain("Explored 'Vega': terran, up to 60 million.");
		expect(lines).toContain("Battle at 'Vega': 2 round(s). Alp lost 3 scout.");
		expect(lines).toContain('Research speed 3: 15/15 EDP - acquired!');
		expect(lines).toContain("Meteor impact at 'Vega' planet 1 (Alp): 3 million died, 1 factories destroyed.");
		expect(lines).toHaveLength(6);
	});
});

describe('every kind of report line', () => {
	const v = { ...view, result: { table: [{ player: 'p2', name: 'Alp (Bob)' }] } };
	const say = (e: Record<string, unknown>) => new Words(v).reportLines([{ star: 'Vega', planet: 0, name: 'Scouts', ...e } as never])[0];
	const cases: [string, Record<string, unknown>][] = [
		["Traders of Alp sold 3 food and bought 2 goods at 'Vega' planet 1. You earned 1 EDP.", { type: 'market_visited', player: 'p1', by: 'p2', star: 'Vega', planet: 0, sold: { food: 3 }, bought: { goods: 2 }, duty: 1 }],
		["Traders of Alp may no longer trade at your colonies.", { type: 'market_rule', by: 'p1', to: 'p2', open: false }],
		["Traders of Alp may trade at your colonies again.", { type: 'market_rule', by: 'p1', to: 'p2', open: true }],
		["Alp no longer lets your traders trade at their colonies.", { type: 'market_rule', by: 'p2', to: 'p1', open: false }],
		["Alp lets your traders in again.", { type: 'market_rule', by: 'p2', to: 'p1', open: true }],
		["Your traders are not let in at 'Vega' any more and go to 'Mira'.", { type: 'traders_turned_back', player: 'p1', fleet: 'f', star: 'Vega', to: 'Mira' }],
		["Traders of Alp bought 2 goods at 'Vega' planet 1.", { type: 'market_visited', player: 'p1', by: 'p2', star: 'Vega', planet: 0, sold: {}, bought: { goods: 2 }, duty: 0 }],
		["Fleet 'Scouts' arrived at 'Vega'.", { type: 'arrived', fleet: 'f' }],
		["Fleet 'Scouts' stopped at 'Vega': enemy ships are there.", { type: 'stopped', fleet: 'f', reason: 'enemy' }],
		["Fleet 'Scouts' stopped: it would leave command range.", { type: 'stopped', fleet: 'f', star: null, reason: 'range' }],
		["Fleet 'Scouts' stopped at 'Vega'.", { type: 'stopped', fleet: 'f' }],
		["Explored 'Vega': no planets (lost 1 scout).", { type: 'explored', planets: [], lost: { scout: 1 } }],
		["The ships at 'Vega' were lost exploring; nothing was learned.", { type: 'exploration_failed' }],
		['You resigned.', { type: 'player_left', player: 'p1', how: 'resigned' }],
		['You were removed for missing the time limit.', { type: 'player_left', player: 'p1', how: 'kicked' }],
		['Alp resigned; their empire is frozen.', { type: 'player_left', player: 'p2', how: 'resigned', policy: 'freeze' }],
		['Alp was removed for missing the time limit; an AI now plays their empire.', { type: 'player_left', player: 'p2', how: 'kicked', policy: 'ai' }],
		['You missed the time limit: your turn was played without orders (your standing orders still acted).', { type: 'turn_skipped', player: 'p1' }],
		['Alp missed the time limit: their turn was played without orders.', { type: 'turn_skipped', player: 'p2' }],
		['You are back in the game.', { type: 'player_back', player: 'p1' }],
		['Alp is back in the game.', { type: 'player_back', player: 'p2' }],
		['The game is over: it ended. See the standings at the top.', { type: 'game_over', reason: 'odd' }],
		['The game is over: it ended; Alp (Bob) won. See the standings at the top.', { type: 'game_over', reason: 'odd', winners: ['p2'] }],
		['The game is over: it ended; Alp (Bob) and Bwbach share the win. See the standings at the top.', { type: 'game_over', reason: 'odd', winners: ['p2', 'p1'] }],
		['Your capital was conquered by Alp. Your empire has fallen; its colonies and ships are neutral now.', { type: 'player_eliminated', player: 'p1', how: 'capital', why: 'conquered', by: 'p2' }],
		["Alp's capital was conquered; that empire has fallen and its colonies and ships are neutral.", { type: 'player_eliminated', player: 'p2', how: 'capital', why: 'conquered' }],
		["Alp's capital fell; that empire has fallen and its colonies and ships are neutral.", { type: 'player_eliminated', player: 'p2', how: 'capital' }],
		['Your empire was eliminated: no fleets and no colonies are left.', { type: 'player_eliminated', player: 'p1' }],
		['Alp was eliminated.', { type: 'player_eliminated', player: 'p2' }],
		["Your capital left 'Vega' on fleet 'Scouts'.", { type: 'capital_loaded' }],
		["Your capital is now at 'Vega' planet 1.", { type: 'capital_landed' }],
		['The capital did not land: no room.', { type: 'capital_failed', reason: 'no room' }],
		['The Vega guards are back to full strength (2 restored).', { type: 'guards_replenished', restored: 2 }],
		['The Vega guards have fallen to you and Alp.', { type: 'guards_defeated', by: ['p1', 'p2'] }],
		["First contact with Alp at 'Vega'. Their name and color now show; you can rename them for yourself in Players.", { type: 'contact', other: 'p2' }],
		['First contact with Alp. Their name and color now show; you can rename them for yourself in Players.', { type: 'contact', other: 'p2', star: null }],
		["Ships of Alp (3 corvette) were seen at 'Vega'.", { type: 'sighting', fleet_owner: 'p2', ships: { corvette: 3 } }],
		["Production at 'Vega' planet 1: growth +5, 9 EDP, spent 7.", { type: 'production', growth: 5, ip: 9, spent: 7 }],
		["Production at 'Vega' planet 1: growth +5, 9 EDP, spent 7, 2 million emigrated (+1 bonus), built 1 transport, installed 1 missile base, 2 EDP lost, 3 million died of overcrowding.",
			{ type: 'production', growth: 5, ip: 9, spent: 7, emigrated: 2, bonus: 1, built: { transport_cet: 1 }, installed: { missile_base: 1 }, lost_ip: 2, died: 3 }],
		["Production at 'Vega' planet 1: growth +20, 0 EDP, spent 0. The colony was so overcrowded that it collapsed: 117 million died, 3 million are left.", { type: 'production', growth: 20, ip: 0, spent: 0, died: 117, population: 3, collapsed: true }],
		["Production at 'Vega' planet 1: growth +0, 0 EDP, spent 0. The colony was so overcrowded that it collapsed: 40 million died, nobody is left.", { type: 'production', growth: 0, ip: 0, spent: 0, died: 40, population: 0, collapsed: true }],
		['Research speed 4: 5/9 EDP.', { type: 'research', tech: 'speed_4', paid: 5, cost: 9 }],
		['Research speed 4: 9/9 EDP - acquired!', { type: 'research', tech: 'speed_4', paid: 9, cost: 9, acquired: true }],
		['Order rejected: no fuel.', { type: 'order_rejected', reason: 'no fuel' }],
		["Your ships killed 3 million people at 'Vega' planet 1 (you asked for 5); 7 million left.", { type: 'ravaged', by: 'p1', killed: 3, asked: 5, population: 7 }],
		["Your ships killed 5 million people at 'Vega' planet 1; 7 million left.", { type: 'ravaged', by: 'p1', killed: 5, asked: 5, population: 7 }],
		["Alp killed 3 million of your people at 'Vega' planet 1; 7 million left.", { type: 'ravaged', by: 'p2', killed: 3, population: 7 }],
		["Your ships destroyed 2 factories at 'Vega' planet 1; 1 left.", { type: 'factories_destroyed', by: 'p1', destroyed: 2, factories: 1 }],
		["Alp destroyed 2 of your factories at 'Vega' planet 1; 1 left.", { type: 'factories_destroyed', by: 'p2', destroyed: 2, factories: 1 }],
		["Factory destruction at 'Vega' planet 1 did not happen: no warships.", { type: 'factories_failed', reason: 'no warships' }],
		["Ravage at 'Vega' planet 1 did not happen: no warships.", { type: 'ravage_failed', reason: 'no warships' }],
		["Fleet 'Scouts' landed 4 million colonists at 'Vega' (planet 1); new colony 4 million.", { type: 'debarked', count: 4, population: 4, new_colony: true }],
		["Fleet 'Scouts' landed 4 million colonists at 'Vega' (planet 1); colony now 9 million.", { type: 'debarked', count: 4, population: 9 }],
		["Fleet 'Scouts' could not colonize: no room.", { type: 'debark_failed', reason: 'no room' }],
		["Colony attack at 'Vega': Alp against Bwbach - called off.", { type: 'colony_attack', attacker: 'p2', owner: 'p1', outcome: 'called_off' }],
		["Battle at 'Vega': 0 round(s). no losses.", { type: 'battle', rounds: [], withdrew: [] }],
		["Battle at 'Vega': 2 round(s). Alp lost 3 scout. Bwbach withdrew to (1.0, 2.0).",
			{ type: 'battle', rounds: [{ destroyed: { p2: { scout: 1 } } }, { destroyed: { p2: { scout: 2 } } }], withdrew: [{ player: 'p1', to: [1, 2] }] }],
		["colony conquered at 'Vega'.", { type: 'colony_conquered' }],
		["colony abandoned at 'Vega': 3 million died (the plague killed everyone).", { type: 'colony_abandoned', lost: 3, cause: 'plague' }],
		["Plague (level 2) at 'Vega' planet 1: 3 million died, 4 left; 2 more turn(s).", { type: 'plague', level: 2, owner: 'p1', killed: 3, population: 4, left: 2 }],
		["Plague (level 2) at 'Vega' planet 1 (Alp): 3 million died, 4 left; it is over.", { type: 'plague', level: 2, owner: 'p2', killed: 3, population: 4, cured: true }],
		["Plague (level 2) at 'Vega' planet 1: 3 million died, 0 left.", { type: 'plague', level: 2, owner: 'p1', killed: 3, population: 0 }],
		["A level 1 plague came with ships at 'Vega' planet 1; it lasts 2 turn(s).", { type: 'disaster', kind: 'plague', level: 1, how: 'ships', turns: 2, owner: 'p1' }],
		["A level 1 plague broke out at 'Vega' planet 1 (Alp); it lasts 2 turn(s).", { type: 'disaster', kind: 'plague', level: 1, turns: 2, owner: 'p2' }],
		["A massive solar flare struck 'Vega': no harm done.", { type: 'disaster', kind: 'flare', planet: null, colonies: [{ planet: 0, killed: 0 }], ships: {} }],
		["A massive solar flare struck 'Vega': planet 1 lost 3 million; Alp lost 1 scout.", { type: 'disaster', kind: 'flare', planet: null, colonies: [{ planet: 0, killed: 3 }], ships: { p2: { scout: 1 } } }],
		["Meteor impact at 'Vega' planet 1 stopped by the warships.", { type: 'disaster', kind: 'meteor', stopped_by: 'warships' }],
		["Asteroid impact at 'Vega' planet 1: 3 million died, 1 factories destroyed.", { type: 'disaster', kind: 'asteroid', killed: 3, factories: 1 }],
		["Asteroid impact at 'Vega' planet 1: 3 million died, 1 factories, 2 missile bases destroyed (the shield halved it).", { type: 'disaster', kind: 'asteroid', killed: 3, factories: 1, bases: 2, shield_halved: true }]
	];
	it.each(cases)('%s', (line, event) => {
		expect(say(event)).toBe(line);
	});
	it("says a fleet's orders for this turn in a few words", () => {
		const none = { moves: {}, debarks: {}, capital: [], fstand: {}, previews: {}, stays: () => false }, say = (o: object) => new Words(v).fleetPlan({ id: 'f' }, { ...none, ...o });
		expect(say({})).toEqual([]);
		expect(say({ moves: { f: 'Vega' } })).toEqual(["→ 'Vega'"]);
		expect(say({ moves: { f: 'Vega' }, previews: { f: { route: [], stops: [[1, 1]] } } })).toEqual(["→ 'Vega' (1 turn)"]);
		expect(say({ moves: { f: [1, 2] }, previews: { f: { route: [], stops: [[1, 1], [1, 2]] } } })).toEqual(['→ (1.0, 2.0) (2 turns)']);
		expect(say({ moves: { f: null } })).toEqual(['holds']);
		expect(say({ stays: () => true })).toEqual(['stays here']);
		expect(say({ stays: () => true, moves: { f: 'Vega' } })).toEqual(["→ 'Vega'"]);
		expect(say({ debarks: { f: [{ count: 3, planet: 0, want: null }, { count: 2, planet: null, want: 'sub_terran' }, { count: 1, planet: null, want: 'any' }] } }))
			.toEqual(['lands 3 on planet 1', 'lands 2 on the best sub-terran planet', 'lands 1 on the best planet']);
		expect(say({ capital: [{ type: 'load_capital', fleet_id: 'f' }, { type: 'land_capital', fleet_id: 'x', planet: 0 }] })).toEqual(['loads the capital']);
		expect(say({ capital: [{ type: 'land_capital', fleet_id: 'f', planet: 1 }], fstand: { f: { targeting: 'weakest' } } })).toEqual(['lands the capital on planet 2', 'own standing orders']);
	});
	it('knows which fleets still need orders', () => {
		const none = { moves: {}, debarks: {}, capital: [], stays: () => false }, has = (f: object, o: object = {}) => new Words(v).hasOrders({ id: 'f', ...f }, { ...none, ...o });
		expect(has({})).toBe(false);
		expect(has({ route: [], destination: null }, { moves: { x: 'Vega' }, debarks: { f: [] }, capital: [{ type: 'load_capital', fleet_id: 'x' }] })).toBe(false);
		expect(has({ destination: 'Vega' })).toBe(true);
		expect(has({ route: [[1, 1]] })).toBe(true);
		expect(has({}, { moves: { f: null } })).toBe(true);
		expect(has({}, { debarks: { f: [{ count: 1, planet: 0, want: null }] } })).toBe(true);
		const nine = { ships: { transport: 5, transport_cet: 4 } }, land = (...n: number[]) => ({ debarks: { f: n.map((count, planet) => ({ count, planet, want: null })) } });
		expect(has(nine, land(3, 3))).toBe(false);                                 // three still to be told where
		expect(has(nine, land(3, 3, 3))).toBe(true);
		expect(has({}, { capital: [{ type: 'load_capital', fleet_id: 'f' }] })).toBe(true);
		expect(has({}, { stays: () => true })).toBe(true);
		const idle = (techs: string[]) => new Words({ ...v, me: { ...v.me, techs } }).idle([{ id: 'a', at: 'Vega', pos: [1, 1] }, { id: 'b', pos: null }, { id: 'c', pos: [2, 2] }, { id: 'd', at: 'Vega', pos: [1, 1], destination: 'Mira' }], none).map((f) => f.id);
		expect(idle([])).toEqual(['a', 'b']);
		expect(idle(['unlimited_ship_communication'])).toEqual(['a', 'b', 'c']);
	});
	it('says where fleets are and how colonies do', () => {
		const words = new Words(v);
		expect(words.fleetName('gone')).toBe('gone');
		expect(words.placeOf({ at: 'Vega' })).toBe("'Vega'");
		expect(words.placeOf({ pos: [1, 2] })).toBe('(1.0, 2.0)');
		expect(words.placeOf({})).toContain('(13.0');
		expect(words.fleetStatus({ name: 'A', pos: null, destination: 'Mira' })).toContain("for 'Mira'");
		expect(words.fleetStatus({ name: 'A', pos: [1, 1] })).toBe("Fleet 'A' at (1.0, 1.0)");
		expect(words.fleetStatus({ name: 'A', pos: [1, 1], at: 'Vega' })).toBe("Fleet 'A' at 'Vega'");
		expect(words.fleetStatus({ name: 'A', pos: [1, 1], destination: 'Mira' })).toContain("in transit to 'Mira'");
		const c = { population: 4, capacity: 40, factories: 1, missile_bases: 1, adv_missile_bases: 1 };
		expect(words.colonyLine(c)).toBe('4 of 40 million · 1 factories · 2 missile bases');
		expect(words.colonyLine({ ...c, mega_missile_bases: 1, shield: true })).toContain('3 missile bases · shielded');
		expect(planetText({ type: 'barren', capacity: 10, settle_as: 'terran' })).toContain('counts as');
		expect(plural(1, 'ship')).toBe('1 ship');
		expect(plural(2, 'ship')).toBe('2 ships');
	});
	it('tells about bioweapons', () => {
		const bio = (...e: object[]) => w.reportLines(e.map((x) => ({ star: 'Vega', planet: 0, ...x })));
		expect(bio({ type: 'plague_project', against: 'alp', worked: true, level: 2, delay: 4 })[0]).toContain('level 2 against Alp, breaks out after about 4 turns');
		expect(bio({ type: 'plague_project', against: 'human', worked: false })[0]).toContain('against Humans failed');
		expect(bio({ type: 'plague_released', delay: 0 }, { type: 'plague_kept', reason: 'you have no ships there' })).toEqual([
			"You released a plague at 'Vega' planet 1.", "The plague was not released at 'Vega' planet 1: you have no ships there. You still have it."]);
		expect(bio({ type: 'scouts_sent_away', owner: 'p1', visitor: 'p2', lost: 1, left: 0 })[0]).toBe("Your colony at 'Vega' planet 1 turned away the scouts of Alp; 1 scout shot down.");
		expect(bio({ type: 'scouts_sent_away', owner: 'p2', visitor: 'p1', lost: 0, left: 1 })[0]).toBe("Alp did not let your scouts land at 'Vega' planet 1; they had to leave.");
		expect(bio({ type: 'charts_traded', by: 'p2', guest: true, stars: ['Mira', 'Deneb', 'Indi'] }, { type: 'charts_traded', by: 'p2', guest: false, stars: ['Mira'] })).toEqual([
			"The colony of Alp at 'Vega' told your crew about the stars 'Mira', 'Deneb' and 'Indi'.", "Visitors from Alp told your colony at 'Vega' about the star 'Mira'."]);
		expect(bio({ type: 'quarantine', name: 'Scouts' })[0]).toContain('in quarantine');
		expect(bio({ type: 'research', tech: 'plague_alp', paid: 10, cost: 10, acquired: true })).toEqual([]);         // the project's own line says it
		expect(standingSummary({ targeting: 'weakest', visitors: 'forbid', quarantine: true })).toBe('aim at their weakest ships');
	});
	it('counts who is aboard', () => {
		expect(aboard({ ships: { transport: 3, scout: 1 } })).toBe(3);
		expect(aboard({ ships: { transport: 3, transport_cet: 2 }, loads: { transport: [8, 8, 3] } })).toBe(21);
		expect(w.reportLines([{ type: 'people_lost', star: 'Vega', count: 8 }])).toEqual(["8 million people went down with their transports at 'Vega'."]);
	});
	it('describes standing orders', () => {
		expect(standingSummary({ targeting: 'weakest', withdraw: { mode: 'rounds', n: 2 }, attack_colonies: { attack: true, stop_after: 1 }, destroy_factories: true }))
			.toBe('aim at their weakest ships; withdraw after 2 rounds; attack colonies, call it off after 1 round');
		expect(withdrawText({ mode: 'never' })).toBe('never withdraw');
		expect(withdrawText({ mode: 'rounds', n: 1 })).toBe('withdraw after 1 round');
		expect(withdrawText({ mode: 'odds', ratio: 3 })).toBe('withdraw when outgunned 3 to 1');
		expect(attackText({ attack: false })).toBe('do not attack colonies');
		expect(attackText({ attack: true })).toBe('attack colonies until they fall');
		expect(attackText({ attack: true, stop_after: 2 })).toContain('2 rounds');
	});
});
