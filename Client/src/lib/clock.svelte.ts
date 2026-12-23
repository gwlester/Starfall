// The time now, in seconds, updated every second while something shows a countdown.
let started = false;
export const clock = $state({ now: Date.now() / 1000 });

/** Start the one-second tick (once; in the browser). */
export function tick(): void {
	if (started || typeof window === 'undefined') return;
	started = true;
	setInterval(() => (clock.now = Date.now() / 1000), 1000);
}
