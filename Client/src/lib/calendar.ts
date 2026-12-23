// The days a month's calendar shows, and date-time field values ("YYYY-MM-DDTHH:MM", local time).
const two = (n: number) => String(n).padStart(2, '0');
export const dayKey = (y: number, m: number, d: number) => `${String(y).padStart(4, '0')}-${two(m + 1)}-${two(d)}`;

/** Month `m` (0-11) moved by `by` months. */
export function shiftMonth(y: number, m: number, by: number): { y: number; m: number } {
	const t = y * 12 + m + by;
	return { y: Math.floor(t / 12), m: ((t % 12) + 12) % 12 };
}
/** The month's weeks: day numbers, null outside the month. `first`: the week's first day (0 = Sunday). */
export function weeks(y: number, m: number, first = 0): (number | null)[][] {
	const lead = (new Date(y, m, 1).getDay() - first + 7) % 7, days = new Date(y, m + 1, 0).getDate();
	const cells = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
	while (cells.length % 7) cells.push(null);
	return Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));
}
/** The field's value with another day: its time stays, or is now when it had none. */
export const withDay = (value: string, day: string, now = new Date()) => `${day}T${value.slice(11, 16) || `${two(now.getHours())}:${two(now.getMinutes())}`}`;
