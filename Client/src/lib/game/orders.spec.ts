import { describe, expect, it, vi } from 'vitest';
import { Orders } from './orders.svelte.ts';
import type { Game } from './game.svelte.ts';

function fakeGame(reply: (path: string, body: unknown) => unknown) {
	return { id: 'g1', call: vi.fn(async (p: string, b: unknown) => reply(p, b)), refreshView: vi.fn(async () => {}) } as unknown as Game & { call: ReturnType<typeof vi.fn> };
}

describe('orders', () => {
	const pending = [
		{ type: 'move', fleet_id: 'f1', destination: 'Vega' },
		{ type: 'move', fleet_id: 'f2', destination: null },
		{ type: 'debark', fleet_id: 'f3', count: 2, planet: 1, want: null },
		{ type: 'debark', fleet_id: 'f3', count: 3, planet: 2, want: null },
		{ type: 'ravage', star: 'Mira', planet: 0, count: 3 },
		{ type: 'destroy_factories', star: 'Mira', planet: 0, count: 4 },
		{ type: 'load_capital', fleet_id: 'f3' },
		{ type: 'standing', targeting: 'weakest' },
		{ type: 'standing', fleet_id: 'f1', withdraw: { mode: 'never' } },
		{ type: 'split', fleet_id: 'f1', ships: { scout: 1 }, new_id: 'x' }
	];
	it('round-trips what the server holds', () => {
		const o = new Orders(fakeGame(() => ({ ok: true })));
		o.sync({ turn: 3, pending });
		expect(o.moves).toEqual({ f1: 'Vega', f2: null });
		expect(o.status).toBe('saved');
		const back = o.list();
		expect(back).toHaveLength(pending.length);
		for (const p of pending) expect(back).toContainEqual(p);
	});
	it('saves after a change and stops waiting', async () => {
		const g = fakeGame((p) => (p.startsWith('route') ? { route: [[1, 2]], stops: [[1, 2]] } : { ok: true }));
		const o = new Orders(g, 0);
		o.sync({ turn: 1, pending: [] });
		expect(await o.moveTo('f1', 'Vega')).toBeNull();
		expect(o.status).toBe('waiting');
		expect(await o.flush()).toBe(true);
		expect(o.status).toBe('saved');
		expect(g.call).toHaveBeenLastCalledWith('orders', { orders: [{ type: 'move', fleet_id: 'f1', destination: 'Vega' }] });
	});
	it('a move given while another change is being saved keeps its route', async () => {
		const g = fakeGame((p) => (p.startsWith('route') ? { route: [[1, 2]], stops: [[1, 2]] } : { ok: true }));
		const o = new Orders(g, 1e6);
		o.sync({ turn: 1, pending: [] });
		o.setCount('ravage', 'Mira#0', 2);
		(g as unknown as { refreshView: () => Promise<unknown> }).refreshView = () => o.moveTo('f1', 'Vega');
		await o.flush();
		expect(o.previews.f1?.stops).toEqual([[1, 2]]);
		o.stop();
	});
	it('shows the reasons when the server refuses', async () => {
		const o = new Orders(fakeGame(() => ({ ok: false, errors: [[0, 'already there']] })), 0);
		o.sync({ turn: 1, pending: [] });
		o.setCount('ravage', 'Mira#0', 2);
		expect(await o.flush()).toBe(false);
		expect(o.status).toBe('error');
		expect(o.errors).toEqual(['already there']);
	});
	it('a refused route is not planned', async () => {
		const o = new Orders(fakeGame(() => ({ error: 'destination must be a star' })), 0);
		o.sync({ turn: 1, pending: [] });
		expect(await o.moveTo('f1', [1, 1])).toBe('destination must be a star');
		expect(o.moves).toEqual({});
	});
	it('one fleet lands on several planets, once on each', () => {
		const o = new Orders(fakeGame(() => ({ ok: true })), 1e6);
		o.sync({ turn: 1, pending: [] });
		const land = (count: number, planet: number | null, want: string | null = null) => o.setDebark('f1', { count, planet, want });
		land(9, 0);
		land(3, 1);
		land(3, null, 'any');
		land(3, 0);
		expect(o.debarks.f1.map((d) => [d.count, d.planet, d.want])).toEqual([[3, 0, null], [3, 1, null], [3, null, 'any']]);
		expect(o.list()).toHaveLength(3);
		land(0, 1);
		expect(o.debarks.f1).toHaveLength(2);
		land(0, 0);
		land(0, null, 'any');
		expect(o.debarks).toEqual({});
		o.stop();
	});
	it('drops orders of fleets that are gone', () => {
		const o = new Orders(fakeGame(() => ({ ok: true })), 1e6);
		o.sync({ turn: 3, pending });
		expect(o.prune(new Set(['f1']))).toBe(3); // f2's move, f3's landings and f3's capital load
		expect(Object.keys(o.moves)).toEqual(['f1']);
		o.stop();
	});
});
