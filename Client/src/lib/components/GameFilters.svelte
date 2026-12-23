<script lang="ts">
	// The filter bar over a games list on the Games page: what to show and in what order.
	import type { Json } from '#lib/api.ts';
	import { NO_FILTER, SORTS, choices, filtering, type GameFilter } from '#lib/gamefilter.ts';

	// kind: 'open' (games not started: open seats count), 'mine' (yours: waiting for my move), 'others' (in play or over)
	let { filter = $bindable(), list, label, kind }: {
		filter: GameFilter; list: Json[]; label: string; kind: 'open' | 'mine' | 'others';
	} = $props();
	const sorts = $derived(SORTS.filter((x) => !x.started || kind !== 'open'));
	const c = $derived(choices(list));
	const PACE: Record<string, string> = { realtime: 'real time (minutes)', days: 'multi-day', none: 'no time limit' };
</script>

<div class="filters" role="group" aria-label={`Filter ${label}`}>
	<input type="search" bind:value={filter.text} placeholder="name" aria-label={`${label}: name contains`} />
	<label>Time <select bind:value={filter.pace} aria-label={`${label}: turn time`}>
		<option value="any">any</option>
		{#each Object.entries(PACE) as [k, v] (k)}<option value={k}>{v}</option>{/each}
	</select></label>
	<label>Creator <select bind:value={filter.creator} aria-label={`${label}: creator`}>
		<option value="">anyone</option>
		{#each c.creators as x (x)}<option value={x}>{x}</option>{/each}
	</select></label>
	<label>Seats <select bind:value={filter.seats} aria-label={`${label}: seats`}>
		<option value={0}>any</option>
		{#each c.seats as n (n)}<option value={n}>{n}</option>{/each}
	</select></label>
	{#if kind === 'mine'}
		<label><input type="checkbox" bind:checked={filter.waiting} /> waiting for my move</label>
	{/if}
	{#if kind === 'open'}
		<label>Open seats <select bind:value={filter.openSeats} aria-label={`${label}: open seats`}>
			<option value={0}>any</option>
			{#each Array.from({ length: c.maxOpen }, (_, i) => i + 1) as n (n)}<option value={n}>{n} or more</option>{/each}
		</select></label>
	{:else}
		<label>State <select bind:value={filter.status} aria-label={`${label}: state`}>
			<option value="">any</option>{#if kind === 'mine'}<option value="lobby">not started</option>{/if}<option value="running">in play</option><option value="finished">finished</option>
		</select></label>
	{/if}
	<label>Map <select bind:value={filter.map} aria-label={`${label}: map`}>
		<option value="">any</option>
		{#each c.maps as x (x)}<option value={x}>{x}</option>{/each}
	</select></label>
	<label>Sort <select bind:value={filter.sort} aria-label={`${label}: sort`}>
		{#each sorts as x (x.id)}<option value={x.id}>{x.label}</option>{/each}
	</select></label>
	{#if filtering(filter)}<button type="button" onclick={() => (filter = { ...NO_FILTER, sort: filter.sort })}>Clear filters</button>{/if}
</div>

<style>
	.filters { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: center; margin: 4px 0 8px; }
	.filters label { display: inline-flex; gap: 4px; align-items: center; }
	.filters input[type='search'] { width: 10em; }
</style>
