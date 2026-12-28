<script lang="ts">
	// Every star on the map: what I know of it, filtered and sorted. Tap a name to open it on the map.
	import type { Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import type { Game } from '../game.svelte.ts';
	import { PLANET, asOf, coord, planetText } from '../text.ts';

	let { g }: { g: Game } = $props();
	const FILTERS = [['all', 'All'], ['explored', 'Explored'], ['unexplored', 'Not explored'], ['room', 'Room to settle']] as const;
	let filter = $state<string>('all');
	let near = $state(false);

	const fleetHere = $derived(new Set((g.mine || []).map((f: Json) => f.at).filter(Boolean)));
	const from = $derived.by(() => {
		const f = g.selected ? g.words?.fleetOf(g.selected) : null;
		return f ? (f.at ? g.star(f.at)?.pos : f.pos) || null : null;
	});
	const free = (p: Json) => !p.colony && p.settle_as !== null;
	const rows = $derived.by(() => {
		const out = [...g.stars.values()].map((s: Json) => ({ s, sys: g.systems.get(s.name) as Json | undefined }))
			.filter(({ sys }) => filter === 'all' || (filter === 'explored' ? !!sys : filter === 'unexplored' ? !sys : !!sys?.planets.some(free)));
		if (near && from) {
			const d = (p: number[]) => (p[0] - from[0]) ** 2 + (p[1] - from[1]) ** 2;
			out.sort((a, b) => d(a.s.pos) - d(b.s.pos));
		}
		return out;
	});
	const owners = (sys: Json) => [...new Set(sys.planets.filter((p: Json) => p.colony).map((p: Json) => p.colony.owner === g.view.me.id ? 'you' : g.words!.sideName(p.colony.owner)))];
	const short = (sys: Json) => sys.planets.length ? sys.planets.map((p: Json) => `${PLANET[p.type]} ${p.capacity}M`).join(', ') : 'no planets';
	let open = $state<string | null>(null);
</script>

<div class="bar" role="group" aria-label="Show">
	{#each FILTERS as [id, label] (id)}<button class={{ on: filter === id }} aria-pressed={filter === id} onclick={() => (filter = id)}>{label}</button>{/each}
</div>
{#if from}<label class="muted near"><input type="checkbox" bind:checked={near} /> Nearest to the selected fleet first</label>{/if}
<p class="muted count">{rows.length} of {g.stars.size} stars</p>

{#each rows as { s, sys } (s.name)}
	<div class="star" data-star-row={s.name}>
		<button class="link" onclick={() => g.openStar(s.name)}><b style="color:{(app.art as Json).starColors[s.color]}">{s.name}</b></button>
		<span class="muted">{s.color} · {coord(s.pos)}</span>
		{#if fleetHere.has(s.name)}<span class="ok">· your fleet</span>{/if}
		<br />
		{#if !sys}<span class="muted">not explored</span>
		{:else}
			<button class="link more" aria-expanded={open === s.name} onclick={() => (open = open === s.name ? null : s.name)}>{short(sys)}</button>
			{#if owners(sys).length}<span class="muted"> · colonies: {owners(sys).join(', ')}</span>{/if}{#if asOf(sys)}<span class="muted"> · {asOf(sys)}</span>{/if}
			{#if open === s.name}
				<ul>{#each sys.planets as p (p.index)}<li>Planet {p.index + 1}: {planetText(p)}{p.colony ? ` [${p.colony.owner === g.view.me.id ? 'yours' : g.words!.sideName(p.colony.owner)}${p.colony.population != null ? ', ' + p.colony.population + ' million' : ''}]` : ''}</li>{/each}</ul>
			{/if}
		{/if}
	</div>
{:else}<p class="muted">No stars match.</p>{/each}

<style>
	.bar { display: flex; gap: 4px; flex-wrap: wrap; margin: 6px 0; }
	.bar button { padding: 3px 8px; font-size: 0.9em; background: none; color: var(--text); border: 1px solid var(--border); }
	.bar button.on { background: var(--button); color: var(--button-text); border-color: var(--button); }
	.near { display: block; margin: 4px 0; }
	.count { margin: 4px 0; font-size: 0.9em; }
	.star { margin: 6px 0; }
	.link { background: none; border: 0; padding: 0; font: inherit; cursor: pointer; color: inherit; text-align: left; }
	.more { text-decoration: underline dotted; }
	ul { margin: 2px 0 0 1.2em; padding: 0; }
</style>
