import { describe, expect, it } from 'vitest';
import { judge, matches, selectors, type Ctx, type Step } from './tutorial.ts';

const v = { fleets: [
	{ id: 'a', name: 'Scouts', mine: true, ships: { scout: 3 }, at: 'Scorpii' },
	{ id: 'b', name: 'Scouts 2', mine: true, ships: { scout: 3 }, at: 'Scorpii' },
	{ id: 't', name: 'Transports', mine: true, ships: { transport: 10 }, at: 'Barnard' },
	{ id: 'x', name: 'Raiders', mine: false, ships: { scout: 1 }, at: 'Scorpii' }], production: { submitted: false } };
const ctx = (o: Partial<Ctx> = {}): Ctx => ({ v, selected: null, starSel: null, tab: 'fleets', moves: {}, debarks: {}, before: {}, ...o });
const scouts = { only: 'scout' };

describe('tutorial steps on screen', () => {
	it('match fleets by their ships, mine only', () => {
		expect(matches({ scout: 2, corvette: 0 }, scouts)).toBe(true);
		expect(matches({ scout: 2, corvette: 1 }, scouts)).toBe(false);
		expect(selectors(v, { id: 's', do: 'select_fleet', say: '', fleet: scouts, highlight: ["[data-fleet-row='{fleet}']", '[data-end]'] }))
			.toEqual(["[data-fleet-row='a']", "[data-fleet-row='b']", '[data-end]']);
	});
	it('explain a wrong star or fleet', () => {
		const star: Step = { id: 'h', do: 'open_star', say: '', star: 'Scorpii' };
		expect(judge(star, ctx({ starSel: 'Kruger' })).hint).toContain('That is Kruger');
		expect(judge(star, ctx({ starSel: 'Scorpii' })).done).toBe(true);
		const sel: Step = { id: 's', do: 'select_fleet', say: '', fleet: scouts };
		expect(judge(sel, ctx({ selected: 't' })).hint).toContain("That is 'Transports'");
		expect(judge(sel, ctx({ selected: 'b' })).done).toBe(true);
	});
	it('a move: right is done, wrong is undone with a reason, a fleet with orders is not reused', () => {
		const mv: Step = { id: 'm', do: 'move', say: '', fleet: scouts, to: 'Hamal' };
		expect(judge(mv, ctx({ moves: { b: 'Hamal' } })).done).toBe(true);
		let r = judge(mv, ctx({ moves: { b: 'Kruger' } }));
		expect([r.done, r.revert, r.hint]).toEqual([false, ['b'], 'That is Kruger. Send it to Hamal, the highlighted star.']);
		r = judge(mv, ctx({ moves: { a: 'Hamal' }, before: { a: 'Kruger' } }));
		expect(r.revert).toEqual(['a']);
		expect(r.hint).toContain('already has its orders');
		r = judge(mv, ctx({ moves: { t: 'Hamal' } }));
		expect(r.hint).toContain("Not 'Transports'");
		expect(judge(mv, ctx({ moves: { b: 'Hamal' }, before: { b: 'Hamal' } })).done).toBe(true);     // after a reload
	});
	it('split, landing and production', () => {
		const sp: Step = { id: 'p', do: 'split', say: '', fleet: scouts, count: 3 };
		expect(judge(sp, ctx()).done).toBe(true);
		expect(judge({ ...sp, count: 2 }, ctx()).hint).toContain('exactly 2');
		const one = { ...v, fleets: v.fleets.filter((f) => f.id !== 'b') };
		expect(judge(sp, ctx({ v: one })).nudge).toContain('First tap the fleet of scouts');
		expect(judge(sp, ctx({ v: one, selected: 'a' })).nudge).toBeUndefined();
		const land: Step = { id: 'l', do: 'debark', say: '', fleet: { only: 'transport' }, at: 'Barnard' };
		expect(judge(land, ctx()).done).toBe(false);
		expect(judge(land, ctx({ debarks: { t: [{ count: 10, planet: 0 }] } })).done).toBe(true);
		expect(judge({ id: 'q', do: 'production', say: '' }, ctx({ v: { ...v, production: { submitted: true } } })).done).toBe(true);
	});
});

describe('the later lessons on screen', () => {
	const w = { fleets: [{ id: 'm', name: 'Corvettes', mine: true, ships: { corvette: 6, cruiser: 1 }, at: 'Scorpii' },
		{ id: 's', name: 'Scouts', mine: true, ships: { scout: 6 }, at: 'Scorpii' }], production: { submitted: true, order: [{ star: 'Scorpii', research: { speed_4: 20 } }] } };
	const c = (o: Partial<Ctx> = {}): Ctx => ({ v: w, selected: null, starSel: null, tab: 'fleets', moves: {}, debarks: {}, before: {}, ...o });
	it('a fleet with several kinds of ship', () => {
		expect(matches({ corvette: 6, cruiser: 1 }, { has: ['corvette', 'cruiser'] })).toBe(true);
		expect(matches({ corvette: 6 }, { has: ['corvette', 'cruiser'] })).toBe(false);
		expect(judge({ id: 'g', do: 'merge', say: '', fleet: { has: ['corvette', 'cruiser'] } }, c()).done).toBe(true);
		expect(judge({ id: 'g', do: 'merge', say: '', fleet: { has: ['scout', 'cruiser'] } }, c()).done).toBe(false);
		const mv: Step = { id: 'a', do: 'move', say: '', fleet: { has: ['corvette', 'cruiser'] }, to: 'Barnard' };
		expect(judge(mv, c({ moves: { s: 'Barnard' } })).hint).toContain('send a fleet of corvettes and cruisers');
	});
	it('research paid at production', () => {
		const pay: Step = { id: 'p', do: 'production', say: '', research: { speed_4: 30 } };
		expect(judge(pay, c()).hint).toContain('at least 30 EDP into speed 4');
		const ok = { ...w, production: { submitted: true, order: [{ research: { speed_4: 30 } }] } };
		expect(judge(pay, c({ v: ok })).done).toBe(true);
	});
	it('standing orders, for the empire and for one fleet', () => {
		const emp: Step = { id: 'e', do: 'standing', say: '', want: { 'withdraw.mode': 'rounds', 'withdraw.n': 1 } };
		expect(judge(emp, c({ standing: { withdraw: { mode: 'rounds', n: 2 } } })).done).toBe(false);
		expect(judge(emp, c({ standing: { targeting: 'spread', withdraw: { mode: 'rounds', n: 1 } } })).done).toBe(true);
		const fl: Step = { id: 'f', do: 'standing', say: '', fleet: { only: 'scout' }, want: { targeting: 'weakest' } };
		expect(judge(fl, c({ fstand: { m: { targeting: 'weakest' } } })).done).toBe(false);
		expect(judge(fl, c({ fstand: { s: { targeting: 'weakest' } } })).done).toBe(true);
	});
});
