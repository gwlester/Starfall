import { describe, expect, it } from 'vitest';
import { dayKey, shiftMonth, weeks, withDay } from './calendar';

describe('calendar', () => {
	it('moves over the year end both ways', () => {
		expect(shiftMonth(2026, 11, 1)).toEqual({ y: 2027, m: 0 });
		expect(shiftMonth(2026, 0, -1)).toEqual({ y: 2025, m: 11 });
	});
	it('lays out whole weeks', () => {
		const w = weeks(2026, 11);                                   // 1 December 2026 is a Tuesday
		expect(w[0]).toEqual([null, null, 1, 2, 3, 4, 5]);
		expect(weeks(2026, 11, 1)[0]).toEqual([null, 1, 2, 3, 4, 5, 6]);
		expect(w.flat().filter(Boolean)).toHaveLength(31);
		expect(weeks(2028, 1).flat().filter(Boolean)).toHaveLength(29);
	});
	it('keeps the time when the day changes', () => {
		expect(withDay('2026-12-23T22:15', dayKey(2027, 0, 4))).toBe('2027-01-04T22:15');
		expect(withDay('', '2027-01-04', new Date(2026, 0, 1, 9, 5))).toBe('2027-01-04T09:05');
	});
});
