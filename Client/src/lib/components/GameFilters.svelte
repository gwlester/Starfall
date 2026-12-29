<script lang="ts">
	// The filter bar over a games list on the Games page: a Filter… button that opens the filters, and the sort order.
	import type { Json } from '#lib/api.ts';
	import MultiPick from './MultiPick.svelte';
	import { LENGTHS, MAKERS, MAP_KINDS, NO_FILTER, SORTS, activeCount, choices, type GameFilter } from '#lib/gamefilter.ts';

	// kind: 'open' and 'needsub' (games not started: open seats count), 'mine' (yours: waiting for my move), 'others' (in play or over)
	let { filter = $bindable(), list, label, kind }: {
		filter: GameFilter; list: Json[]; label: string; kind: 'open' | 'needsub' | 'mine' | 'others';
	} = $props();
	let shown = $state(false);
	const id = $derived(`filters-${kind}`);
	const lobby = $derived(kind === 'open' || kind === 'needsub');
	const sorts = $derived(SORTS.filter((x) => !x.started || !lobby));
	const c = $derived(choices(list));
	const n = $derived(activeCount(filter));
	const PACE: Record<string, string> = { realtime: 'real time (minutes)', days: 'multi-day', none: 'no time limit' };
	type Value = string | number;
	type Field = { [K in keyof GameFilter]: GameFilter[K] extends Value[] ? K : never }[keyof GameFilter];
	// one pulldown: the field, its label, its values and their names; a filter with nothing to choose between is left out.
	// A value that is ticked stays in it when the last game that has it leaves the list.
	const pick = (field: Field, name: string, values: Value[], names: Record<string, string> = {}, any = 'any') => {
		const on = filter[field] as Value[];
		return { field, name, any, on, opts: [...values, ...on.filter((v) => !values.includes(v))].map((v): [Value, string] => [v, names[v] ?? String(v)]) };
	};
	const ON_OFF = { on: 'on', off: 'off' };
	const STATES = { lobby: 'not started', running: 'in play', finished: 'finished' };
	const picks = $derived([
		pick('pace', 'Turn time', Object.keys(PACE), PACE),
		pick('creator', 'Creator', c.creators, {}, 'anyone'),
		pick('maker', 'Made by', c.makers, MAKERS, 'anyone'),
		pick('seats', 'Seats', c.seats),
		...(!lobby ? [pick('status', 'State', kind === 'mine' ? ['lobby', 'running', 'finished'] : ['running', 'finished'], STATES)] : []),
		pick('ai', 'AI players', ['with', 'without'], { with: 'with AIs', without: 'people only' }),
		pick('scenario', 'Scenario', ['standard', 'space_gamer_2'], { space_gamer_2: 'quick start' }),
		pick('length', 'Length', c.lengths, LENGTHS),
		pick('mapKind', 'Kind of map', c.mapKinds, MAP_KINDS),
		pick('map', 'Map', c.maps),
		pick('visibility', 'Who may join', ['public', 'invite'], { invite: 'invitation only' }),
		pick('ctf', 'Capture the Flag', ['on', 'off'], ON_OFF),
		pick('disasters', 'Disasters', ['on', 'off'], ON_OFF)
	].filter((s) => s.opts.length > 1 || s.on.length));
</script>

<div class="bar">
	<button type="button" aria-expanded={shown} aria-controls={id} aria-label={`Filter ${label}`} onclick={() => (shown = !shown)}>Filter…{n ? ` (${n})` : ''}</button>
	<label>Sort <select bind:value={filter.sort} aria-label={`${label}: sort`}>
		{#each sorts as x (x.id)}<option value={x.id}>{x.label}</option>{/each}
	</select></label>
	{#if n}<button type="button" onclick={() => (filter = { ...NO_FILTER, sort: filter.sort })}>Clear filters</button>{/if}
</div>
{#if shown}
	<div class="filters" {id} role="group" aria-label={`Filters for ${label}`}>
		<label>Name <input type="search" bind:value={filter.text} placeholder="contains" aria-label={`${label}: name contains`} /></label>
		{#if kind === 'mine'}<label class="check"><input type="checkbox" bind:checked={filter.waiting} /> waiting for my move</label>{/if}
		{#if lobby && (c.maxOpen > 1 || filter.openSeats)}
			<label>Open seats <select bind:value={filter.openSeats} aria-label={`${label}: open seats`}>
				<option value={0}>any</option>{#each { length: Math.max(c.maxOpen, filter.openSeats) } as _, i (i)}<option value={i + 1}>{i + 1} or more</option>{/each}
			</select></label>
		{/if}
		{#each picks as s (s.field)}
			<div class="field"><span>{s.name}</span>
				<MultiPick value={s.on} options={s.opts} any={s.any} label={`${label}: ${s.name.toLowerCase()}`} onchange={(v) => (filter = { ...filter, [s.field]: v })} /></div>
		{/each}
	</div>
{/if}

<style>
	.bar { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: center; margin: 4px 0 6px; }
	.bar label { display: inline-flex; gap: 4px; align-items: center; }
	.filters { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 17rem), 1fr)); gap: 6px 16px;
		margin: 0 0 10px; padding: 8px 10px; border: 1px solid var(--border); border-radius: 8px; background: var(--panel); }
	.filters > label, .field { display: flex; gap: 6px; align-items: center; justify-content: space-between; }
	.filters label.check { justify-content: flex-start; }
	.filters select, .filters input[type='search'] { flex: 1; min-width: 0; max-width: 11rem; }
</style>
