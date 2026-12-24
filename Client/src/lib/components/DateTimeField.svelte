<script lang="ts">
	// A date field, with a time unless `dateOnly`, and our own calendar: the browser's cannot be restyled (Chrome's month arrows point up
	// and down). The date and time can still be typed in the field itself.
	import { dayKey, shiftMonth, weeks, withDay } from '#lib/calendar.ts';

	// quiet: the label is for screen readers only (a table's column says it); onchange: a day was picked, typed or cleared
	let { label, value = $bindable(''), dateOnly = false, quiet = false, onchange = undefined }:
		{ label: string; value: string; dateOnly?: boolean; quiet?: boolean; onchange?: (value: string) => void } = $props();
	let at = $state('');
	const W = 280, H = 330;
	let open = $state(false), shown = $state({ y: 2000, m: 0 }), root = $state<HTMLElement | null>(null), toggle = $state<HTMLButtonElement | null>(null);
	const first = (() => {
		try {
			const l = new Intl.Locale(navigator.language) as Intl.Locale & { getWeekInfo?: () => { firstDay: number }; weekInfo?: { firstDay: number } };
			return ((l.getWeekInfo?.() ?? l.weekInfo)?.firstDay ?? 7) % 7;
		} catch { return 0; }
	})();
	const names = Array.from({ length: 7 }, (_, i) => new Date(2023, 0, 1 + first + i).toLocaleDateString(undefined, { weekday: 'short' }));   // 1 January 2023: a Sunday
	const title = $derived(new Date(shown.y, shown.m, 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' }));
	const now = new Date(), today = dayKey(now.getFullYear(), now.getMonth(), now.getDate());

	function show() {
		// fixed to the window, so a scrolling table does not cut it off; above the field when there is no room below, over it in a low window
		const b = root!.getBoundingClientRect();
		at = `left:${Math.max(4, Math.min(b.left, innerWidth - W - 4))}px;`
			+ (b.bottom + 4 + H > innerHeight && b.top > H ? `bottom:${document.documentElement.clientHeight - b.top + 4}px` : `top:${Math.max(4, Math.min(b.bottom + 4, innerHeight - H - 4))}px`);
		const d = value ? new Date(value.slice(0, 10) + 'T00:00') : new Date();
		shown = { y: d.getFullYear(), m: d.getMonth() };
		open = !open;
	}
	function close() {
		open = false;
		toggle?.focus();
	}
	function set(v: string) {
		value = v;
		close();
		onchange?.(v);
	}
	const pick = (day: string) => set(dateOnly ? day : withDay(value, day));
	const key = (d: number) => dayKey(shown.y, shown.m, d);
	const long = (d: number) => new Date(shown.y, shown.m, d).toLocaleDateString(undefined, { dateStyle: 'full' });
</script>

<svelte:window onscrollcapture={() => (open = false)} onresize={() => (open = false)} onpointerdown={(e) => open && !root?.contains(e.target as Node) && (open = false)} />
<!-- svelte-ignore a11y_no_static_element_interactions -->
<span class="field" bind:this={root} onkeydown={(e) => e.key === 'Escape' && open && close()}>
	{#if quiet}<input type={dateOnly ? 'date' : 'datetime-local'} aria-label={label} bind:value onchange={() => onchange?.(value)} />
	{:else}<label>{label} <input type={dateOnly ? 'date' : 'datetime-local'} bind:value onchange={() => onchange?.(value)} /></label>{/if}
	<button type="button" bind:this={toggle} aria-label="{label}: calendar" aria-expanded={open} onclick={show}>
		<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.5h12v10.5H2z M2 6.5h12 M5 1.5v3 M11 1.5v3" fill="none" stroke="currentColor" stroke-width="1.4" /></svg></button>
	{#if open}
		<div class="cal" role="dialog" aria-label="{label}: pick a day" style="{at};width:{W}px">
			<div class="head">
				<button type="button" aria-label="Previous month" title="Previous month" onclick={() => (shown = shiftMonth(shown.y, shown.m, -1))}>◀</button>
				<b aria-live="polite">{title}</b>
				<button type="button" aria-label="Next month" title="Next month" onclick={() => (shown = shiftMonth(shown.y, shown.m, 1))}>▶</button>
			</div>
			<div class="grid">
				{#each names as n (n)}<span class="muted">{n}</span>{/each}
				{#each weeks(shown.y, shown.m, first).flat() as d, i (i)}
					{#if d}
						<button type="button" class={['day', { on: value.startsWith(key(d)), today: key(d) === today }]} aria-label={long(d)} aria-pressed={value.startsWith(key(d))} onclick={() => pick(key(d))}>{d}</button>
					{:else}<span></span>{/if}
				{/each}
			</div>
			<div class="foot"><button type="button" onclick={() => set('')}>Clear</button><button type="button" onclick={() => pick(today)}>Today</button></div>
		</div>
	{/if}
</span>

<style>
	.field { position: relative; display: inline-flex; gap: 4px; align-items: center; }
	input::-webkit-calendar-picker-indicator { display: none; }
	.field > button { padding: 6px 8px; line-height: 0; }
	.cal { position: fixed; z-index: 20; max-width: 98vw; box-sizing: border-box; padding: 8px; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; box-shadow: 0 6px 20px #0006; }
	.head, .foot { display: flex; justify-content: space-between; align-items: center; }
	.head { margin-bottom: 6px; }
	.foot { margin-top: 6px; }
	.grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; text-align: center; }
	.grid .muted { font-size: 0.8em; }
	.day { padding: 5px 0; background: none; color: var(--text); border-color: transparent; }
	.day:hover { border-color: var(--border); }
	.day.today { border-color: var(--accent); }
	.day.on { background: var(--accent); color: var(--bg); font-weight: 600; }
</style>
