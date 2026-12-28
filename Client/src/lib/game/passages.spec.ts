import { describe, expect, it, vi } from 'vitest';
import { Orders } from './orders.svelte.ts';
import type { Game } from './game.svelte.ts';
import { atEnd, ways, wayOf, wayText } from './passages.ts';
import { Words, devices, standingSummary } from './text.ts';

const view = {
	turn: 5, me: { id: 'p1', entry: [0, 0], techs: [] }, players: [{ id: 'p2', side_name: 'Alp' }],
	fleets: [{ id: 'f1', name: 'Survey Ships', mine: true, pos: [3, 3], at: null, ships: { survey_ship: 1 }, route: [] }],
	passages: { ruins: { Mira: 'rubble' }, gates: [{ star: 'Vega', old: false, closed: 0 }, { star: 'Mira', old: true, closed: 8 }],
		wormholes: [{ id: 'w1', name: 'Ember', loose: true, closed: 0, ends: [{ pos: [1, 1], star: 'Vega' }, null] }, { id: 'w2', name: 'Sable', loose: false, closed: 7, ends: [{ pos: [3, 3], star: null }, { pos: [9, 9], star: 'Mira' }] }] }
};
const all = ways(view, (n) => (n === 'Vega' ? [1, 1] : [9, 9]));
const w = new Words(view);
const none = { moves: {}, debarks: {}, capital: [], fstand: {}, previews: {}, stays: () => false };

describe('wormholes and gates', () => {
	it('lists each way through, from the ends I know', () => {
		expect(all.map((x) => x.key)).toEqual(['w1:1', 'w2:0', 'w2:1', 'gate:Vega:Mira', 'gate:Mira:Vega']);
		expect(all.map(wayText)).toEqual(['wormhole Ember to an unknown place', 'wormhole Sable to empty space at (3.0, 3.0)', "wormhole Sable to 'Mira'", "gate to 'Mira'", "gate to 'Vega'"]);
		expect(all.map((x) => x.closed)).toEqual([0, 7, 7, 8, 8]);
		expect(ways({}, () => [0, 0])).toEqual([]);
	});
	it('knows which ways start where a fleet is', () => {
		const from = (f: object) => all.filter((x) => atEnd(f, x.near)).map((x) => x.key);
		expect(from({ at: 'Vega', pos: [1, 1] })).toEqual(['w1:1', 'gate:Vega:Mira']);
		expect(from({ at: null, pos: [3, 3] })).toEqual(['w2:1']);
		expect(from({ at: 'Sirius', pos: [5, 5] })).toEqual([]);
		expect(from({ at: null, pos: null })).toEqual([]);
	});
	it('finds the way an order means', () => {
		expect(wayOf(all, { way: 'gate', start: 'Vega', to: 'Mira' })?.key).toBe('gate:Vega:Mira');
		expect(wayOf(all, { way: 'w2', start: null, to: 0 })?.key).toBe('w2:0');
		expect(wayOf(all, null)).toBeUndefined();
	});
	it('tells a fleet card what is planned, and which fleets wait for orders', () => {
		const f = view.fleets[0];
		expect(w.fleetPlan(f, { ...none, jumps: { f1: { way: 'w2', start: null, to: 1 } } })).toEqual(["through wormhole Sable to 'Mira'"]);
		expect(w.fleetPlan(f, { ...none, jumps: { f1: { way: 'w1', start: null, to: 1 } } })).toEqual(['through wormhole Ember']);
		expect(w.fleetPlan({ ...f, jump: { way: 'gate', start: 'Vega', to: 'Mira' } }, none)).toEqual(["through the gate at 'Vega' to 'Mira'"]);
		expect(w.idle([f], none)).toHaveLength(1);                       // in empty space, and may be sent on
		expect(w.idle([f], { ...none, jumps: { f1: { way: 'w1', start: null, to: 1 } } })).toHaveLength(0);
		expect(w.fleetStatus({ ...f, jump: { way: 'w2', start: null, to: 1 } })).toContain('waiting to go through');
	});
	it('says what happened', () => {
		const say = (e: Record<string, unknown>) => w.reportLines([{ star: 'Vega', name: 'Scouts', fleet: 'f1', ...e } as never])[0];
		expect(say({ type: 'jumped', way: 'w1', to: [3, 3] })).toBe("Fleet 'Scouts' went through the wormhole and came out at (3.0, 3.0).");
		expect(say({ type: 'jumped', way: 'gate', at: 'Mira' })).toBe("Fleet 'Scouts' went through the gate and came out at 'Mira'.");
		expect(say({ type: 'jump_waits', until: 9 })).toBe("Fleet 'Scouts' waits: the way through is closed until turn 9.");
		expect(say({ type: 'jump_failed', reason: 'x' })).toBe("Fleet 'Scouts' could not go through: x.");
		expect(say({ type: 'passage_found', name: 'Ember', loose: true, leads: false, ends: [{ pos: [1, 2], star: null }] })).toBe('Found an unstable wormhole, Ember, at (1.0, 2.0). Nobody of yours knows where it leads.');
		expect(say({ type: 'passage_found', name: 'Sable', loose: false, leads: true, ends: [{ pos: [1, 2], star: 'Vega' }] })).toBe("Found a stable wormhole, Sable, at 'Vega'.");
		expect(say({ type: 'passage_found', name: 'Sable', loose: null, leads: true, ends: [{ pos: [1, 2], star: 'Vega' }] })).toBe("Found a wormhole, Sable, at 'Vega'.");
		expect(say({ type: 'archive_found', points: 25, tech: 'speed_3' })).toBe("Your settlers at 'Vega' read the archive in the ruins: 25 EDP toward speed 3.");
		expect(say({ type: 'stopped', reason: 'well', by: 'p2' })).toBe("Fleet 'Scouts' was held for the rest of the turn by the gravity well of Alp at 'Vega'.");
		expect(say({ type: 'caught_in_well', fleet_owner: 'p2', ships: { cruiser: 2 } })).toBe("Your gravity well at 'Vega' stopped ships of Alp (2 cruiser).");
		expect([devices({}), devices({ gate: 1 }), devices({ gate: 2, gravity_well: 1 })]).toEqual(['', ', half a jump gate', ', a jump gate, a gravity well']);
	});
	it('a jump takes the place of a move, and is saved', async () => {
		const g = { id: 'g1', call: vi.fn(async (p: string) => (p.startsWith('route') ? (p.includes('w9') ? { error: 'no' } : { route: [], stops: [] }) : { ok: true })), refreshView: vi.fn(async () => {}) } as unknown as Game;
		const o = new Orders(g, 0), j = { way: 'gate', start: 'Vega', to: 'Mira' };
		o.sync({ turn: 1, pending: [{ type: 'move', fleet_id: 'f1', destination: 'Vega' }] });
		expect(await o.jump('f1', { way: 'w9', start: null, to: 1 })).toBe('no');
		expect(await o.jump('f1', j)).toBeNull();
		expect(o.list()).toEqual([{ type: 'jump', fleet_id: 'f1', ...j }]);
		const again = new Orders(g, 0);
		again.sync({ turn: 1, pending: o.list() });
		expect(again.jumps).toEqual({ f1: j });
		await o.moveTo('f1', 'Mira');
		expect(o.jumps).toEqual({});
		await o.jump('f1', j);
		o.cancelMove('f1');
		expect(o.list()).toEqual([]);
		o.stop(); again.stop();
	});
});

describe('ships seen unclearly, and cloaking', () => {
	it('is told in words', () => {
		const say = (e: Record<string, unknown>) => w.reportLines([{ type: 'sighting', star: 'Vega', fleet_owner: 'p2', ships: {}, ...e } as never])[0];
		expect(say({ dim: 'armed' })).toBe("Ships of Alp (some warships) were seen at 'Vega'.");
		expect(say({ dim: 'other' })).toBe("Ships of Alp (some ships without weapons) were seen at 'Vega'.");
		expect(say({ ships: { scout: 2 } })).toBe("Ships of Alp (2 scout) were seen at 'Vega'.");
		expect(standingSummary({ cloak: 'on' })).toBe('cloaked where possible');
	});
});
