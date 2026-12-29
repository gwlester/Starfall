import { describe, expect, it } from 'vitest';
import { great, lossOf } from './losses.ts';
import { Words } from './text.ts';

const w = new Words({ turn: 6, me: { id: 'p1', entry: [0, 0] }, players: [{ id: 'p1', side_name: 'Bwbach' }, { id: 'p2', side_name: 'Alp' }], fleets: [], result: null });
const at = { star: 'Vega', planet: 0 };

describe('what I lost', () => {
	it.each([
		['ships of mine in a battle', { type: 'battle', rounds: [{ destroyed: { p1: { corvette: 1 }, p2: { scout: 4 } } }, { destroyed: { p1: { corvette: 2 } } }] }, { ships: { corvette: 3 } }, true],
		['a battle only they lost ships in', { type: 'battle', rounds: [{ destroyed: { p2: { scout: 1 } } }] }, null, false],
		['ships that attacked a colony', { type: 'colony_attack', attacker: 'p1', owner: 'p2', outcome: 'repelled', rounds: [{ attackers_lost: { cruiser: 1 }, bases_lost: { missile_base: 2 } }] }, { ships: { cruiser: 1 } }, true],
		['a colony of mine', { type: 'colony_attack', attacker: 'p2', owner: 'p1', outcome: 'conquered', rounds: [{ attackers_lost: { cruiser: 1 }, bases_lost: { missile_base: 2 } }] }, { bases: 2, colony: { how: 'conquered', by: 'p2' } }, true],
		['only bases', { type: 'colony_attack', attacker: 'p2', owner: 'p1', outcome: 'repelled', rounds: [{ bases_lost: { missile_base: 2 } }] }, { bases: 2 }, false],
		['a shielded colony', { type: 'colony_attack', attacker: 'p2', owner: 'p1', outcome: 'shielded', rounds: [] }, null, false],
		['a colony I took from another', { type: 'colony_conquered', by: 'p1', participants: ['p2', 'p1'] }, null, false],
		['an occupied colony that changes hands', { type: 'colony_conquered', by: 'p2', participants: ['p1', 'p2'] }, { heldBy: 'p2' }, false],
		['people killed by me', { type: 'colony_abandoned', participants: ['p1', 'p2'] }, null, false],
		['everyone of mine killed', { type: 'colony_abandoned', participants: ['p2', 'p1'] }, { colony: { how: 'gone' } }, true],
		['a collapse', { type: 'production', collapsed: true, died: 40, population: 3 }, { people: 40, colony: { how: 'collapsed', left: 3 } }, true],
		['a quiet production', { type: 'production', died: 0 }, null, false],
		['a colony won over', { type: 'assimilation', how: 'done', by: 'p2' }, { colony: { how: 'won', by: 'p2' } }, true],
		['one I won over', { type: 'assimilation', how: 'done', by: 'p1' }, null, false],
		['a colony I held, back with its owner', { type: 'hold_lost', how: 'left', owner: 'p2' }, { colony: { how: 'left', by: 'p2' } }, true],
		['a colony I held, taken by somebody', { type: 'hold_lost', how: 'taken', owner: 'p2' }, { colony: { how: 'taken' } }, true],
		['scouts lost exploring', { type: 'explored', lost: { scout: 1 } }, { ships: { scout: 1 } }, true],
		['no loss exploring', { type: 'explored', lost: {} }, null, false],
		['traders', { type: 'traders_chased', owner: 'p1', lost: { trader_small: 1 }, taken: { p2: { trader_large: 2 } } }, { ships: { trader_small: 1 }, taken: { trader_large: 2 } }, true],
		['traders of others', { type: 'traders_chased', owner: 'p2', lost: { trader_small: 1 }, taken: {} }, null, false],
		['my scouts sent away', { type: 'scouts_sent_away', owner: 'p2', visitor: 'p1', lost: 2 }, { ships: { scout: 2 } }, true],
		['a flare', { type: 'disaster', kind: 'flare', colonies: [{ planet: 0, owner: 'p1', killed: 3 }, { planet: 1, owner: 'p2', killed: 9 }], ships: { p2: { scout: 1 } } }, { people: 3 }, false],
		['a stopped meteor', { type: 'disaster', kind: 'meteor', owner: 'p1', stopped_by: 'warships' }, null, false],
		['an asteroid', { type: 'disaster', kind: 'asteroid', owner: 'p1', killed: 3, factories: 1, bases: 2 }, { people: 3, factories: 1, bases: 2 }, false],
		['buoys', { type: 'buoy_silent', at: [[0, 0], [1, 1]] }, { buoys: 2 }, false],
		['my empire', { type: 'player_eliminated', player: 'p1' }, { empire: true }, true],
		['another empire', { type: 'player_eliminated', player: 'p2' }, null, false]
	])('%s', (_, e, loss, big) => {
		const l = lossOf(e, 'p1');
		expect(l).toEqual(loss);
		expect(great(l)).toBe(big);
	});
	it('is told in words, ships by star', () => {
		const lost = (n: number) => [{ destroyed: { p1: { corvette: n } } }];
		expect(w.losses([
			{ type: 'battle', star: 'Vega', rounds: lost(1) }, { type: 'explored', star: 'Vega', lost: { scout: 1 } }, { type: 'battle', star: 'Mira', rounds: lost(2) },
			{ type: 'traders_chased', star: 'Mira', owner: 'p1', lost: {}, taken: { p2: { trader_small: 1 } } },
			{ type: 'colony_attack', ...at, attacker: 'p2', owner: 'p1', outcome: 'conquered', rounds: [{ bases_lost: { missile_base: 1 } }] },
			{ type: 'ravaged', star: 'Mira', planet: 1, by: 'p2', owner: 'p1', killed: 4, population: 0 }, { type: 'colony_abandoned', star: 'Mira', planet: 1, participants: ['p2', 'p1'] },
			{ type: 'production', star: 'Rigel', planet: 0, collapsed: true, died: 9, population: 0 }, { type: 'colony_abandoned', star: 'Rigel', planet: 0, participants: ['p1'], lost: 0 },
			{ type: 'factories_destroyed', ...at, by: 'p2', owner: 'p1', destroyed: 1, factories: 0 }, { type: 'buoy_silent', at: [[1, 2]] }, { type: 'colony_conquered', ...at, by: 'p2' }, { type: 'player_eliminated', player: 'p1' }
		])).toEqual({
			ships: ["1 corvette, 1 scout at 'Vega'", "2 corvette at 'Mira'", "1 small trader at 'Mira', captured"],
			colonies: ["Colony at 'Vega' planet 1: conquered by Alp", "Colony at 'Mira' planet 2: everyone was killed by Alp", "Colony at 'Rigel' planet 1: collapsed, nobody is left", 'Your empire: it has fallen'],
			small: ["1 missile base at 'Vega' planet 1", "4 million people at 'Mira' planet 2", "9 million people at 'Rigel' planet 1", "1 factory at 'Vega' planet 1", '1 sensor buoy at (1.0, 2.0)', "your occupied colony at 'Vega' planet 1 is held by Alp now"]
		});
	});
	it.each([
		[{ how: 'left' }, "Colony at 'Vega' planet 1: you no longer hold it, and it is Alp's again", "You no longer hold the colony at 'Vega' planet 1: no warship of yours is there any more, and it is Alp's again."],
		[{ how: 'taken', by: 'p2' }, "Colony at 'Vega' planet 1: you no longer hold it, Alp does", "You no longer hold the colony at 'Vega' planet 1: Alp holds it now."],
		[{ how: 'taken' }, "Colony at 'Vega' planet 1: you no longer hold it, somebody else does", "You no longer hold the colony at 'Vega' planet 1: somebody else holds it now."],
		[{ how: 'empty' }, "Colony at 'Vega' planet 1: you held it, and nobody is left", "You no longer hold the colony at 'Vega' planet 1: nobody is left there."]
	])('a colony I held: %j', (more, lost, line) => {
		const e = [{ type: 'hold_lost', ...at, owner: 'p2', ...more }];
		expect(w.losses(e).colonies).toEqual([lost]);
		expect(w.reportItems(e)).toEqual([{ text: line, loss: 'great' }]);
	});
	it('marks the line of a battle, not its rounds, and no moves', () => {
		const items = w.reportItems([{ type: 'move', fleet: 'f', name: 'Scouts', to: [1, 1], at: 'Mira' }, { type: 'battle', star: 'Vega', withdrew: [], rounds: [{ round: 1, damage: { p1: 4 }, destroyed: { p1: { corvette: 1 } } }] }, { type: 'factories_destroyed', ...at, by: 'p2', owner: 'p1', destroyed: 1, factories: 0 }]);
		expect(items.map((x) => x.loss)).toEqual([null, 'great', null, 'small']);
	});
});
