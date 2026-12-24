<script lang="ts">
	// The filter bar over a games list on the Games page: a Filter… button that opens the filters, and the sort order.
	import type { Json } from '#lib/api.ts';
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
	type Opt = [string | number, string];
	// one select: the field, its label and its choices; a filter with nothing to choose between is left out
	const pick = (field: keyof GameFilter, name: string, opts: Opt[], any = 'any') => ({ field, name, opts: [['', any] as Opt, ...opts] });
	const selects = $derived([
		pick('pace', 'Turn time', Object.entries(PACE)),
		pick('creator', 'Creator', c.creators.map((x): Opt => [x, x]), 'anyone'),
		pick('maker', 'Made by', c.makers.map((m): Opt => [m, MAKERS[m]]), 'anyone'),
		pick('seats', 'Seats', c.seats.map((x): Opt => [x, String(x)])),
		...(lobby ? [pick('openSeats', 'Open seats', Array.from({ length: c.maxOpen }, (_, i): Opt => [i + 1, `${i + 1} or more`]))] : []),
		...(!lobby ? [pick('status', 'State', [...(kind === 'mine' ? [['lobby', 'not started'] as Opt] : []), ['running', 'in play'], ['finished', 'finished']])] : []),
		pick('ai', 'AI players', [['with', 'with AIs'], ['without', 'people only']]),
		pick('scenario', 'Scenario', [['standard', 'standard'], ['space_gamer_2', 'quick start']]),
		pick('length', 'Length', c.lengths.map((l): Opt => [l, LENGTHS[l]])),
		pick('mapKind', 'Kind of map', c.mapKinds.map((k): Opt => [k, MAP_KINDS[k]])),
		pick('map', 'Map', c.maps.map((x): Opt => [x, x])),
		pick('visibility', 'Who may join', [['public', 'public'], ['invite', 'invitation only']]),
		pick('ctf', 'Capture the Flag', [['on', 'on'], ['off', 'off']]),
		pick('disasters', 'Disasters', [['on', 'on'], ['off', 'off']])
	].filter((s) => s.opts.length > 2 || get(s.field)));
	// a select's '' means "any"; the pace keeps 'any' and the number filters 0 for that
	function get(f: keyof GameFilter): string | number {
		const v = filter[f];
		return f === 'pace' && v === 'any' ? '' : typeof v === 'boolean' ? '' : v || '';
	}
	function set(f: keyof GameFilter, v: string) {
		const numeric = f === 'seats' || f === 'openSeats';
		filter = { ...filter, [f]: f === 'pace' ? v || 'any' : numeric ? Number(v) || 0 : v };
	}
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
		{#each selects as s (s.field)}
			<label>{s.name} <select value={get(s.field)} onchange={(e) => set(s.field, e.currentTarget.value)} aria-label={`${label}: ${s.name.toLowerCase()}`}>
				{#each s.opts as [v, t] (v)}<option value={v}>{t}</option>{/each}
			</select></label>
		{/each}
	</div>
{/if}

<style>
	.bar { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: center; margin: 4px 0 6px; }
	.bar label { display: inline-flex; gap: 4px; align-items: center; }
	.filters { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 17rem), 1fr)); gap: 6px 16px;
		margin: 0 0 10px; padding: 8px 10px; border: 1px solid var(--border); border-radius: 8px; background: var(--panel); }
	.filters label { display: flex; gap: 6px; align-items: center; justify-content: space-between; }
	.filters label.check { justify-content: flex-start; }
	.filters select, .filters input[type='search'] { flex: 1; min-width: 0; max-width: 11rem; }
</style>
