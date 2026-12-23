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
		expect(judge(sp, ctx({ v: one })).hint).toContain('First tap the fleet of scouts');
		expect(judge(sp, ctx({ v: one, selected: 'a' })).hint).toBeUndefined();
		const land: Step = { id: 'l', do: 'debark', say: '', fleet: { only: 'transport' }, at: 'Barnard' };
		expect(judge(land, ctx()).done).toBe(false);
		expect(judge(land, ctx({ debarks: { t: { count: 10, planet: 0 } } })).done).toBe(true);
		expect(judge({ id: 'q', do: 'production', say: '' }, ctx({ v: { ...v, production: { submitted: true } } })).done).toBe(true);
	});
});
