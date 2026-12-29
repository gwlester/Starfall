import { describe, expect, it } from 'vitest';
import { pathText, paths, pathsAt, payText } from './tracks.ts';

const t = (id: string, status: string, more = {}) => ({ id, status, level: 1, cost: 30, base_cost: 30, paid: 0, ...more });
const R = { tracks: { warships: [t('cruiser_tech', 'available')], ship_speed: [t('speed_3', 'owned'), t('speed_4', 'in_progress', { paid: 5 }), t('speed_5', 'locked')], medicine: [] } };

describe('research paths', () => {
	it('are listed in their own order, without empty ones', () => {
		expect(paths(R).map((p) => p.label)).toEqual(['Ship speed', 'Warships']);
		expect(paths(null)).toEqual([]);
		expect(paths(R).map((p) => pathText(p.rows))).toEqual(['1 of 3 owned, 1 in progress', '0 of 1 owned']);
	});
	it('show a colony the whole path, with what it can pay for at its own price', () => {
		const all = pathsAt(R, { research: [{ id: 'speed_4', cost: 15, paid: 0, halved: true }, { id: 'odd', cost: 9, paid: 2 }] });
		expect(all.map((p) => p.id)).toEqual(['ship_speed', 'warships', 'other']);
		expect(all[0].rows.map((r) => [r.status, r.cost, !!r.can])).toEqual([['owned', 30, false], ['available', 15, true], ['locked', 30, false]]);
		expect(all[1].rows[0].can).toBeUndefined();
		expect(all[2].rows[0]).toMatchObject({ status: 'in_progress', can: true });
	});
	it('say what is paid', () => {
		expect(payText({ speed_4: 20, odd: 0, cruiser_tech: 5 })).toBe('20 to speed 4, 5 to cruiser tech');
		expect(payText({ speed_4: 20, cruiser_tech: 5 }, ['speed_4'])).toBe('20 to speed 4');
	});
});
