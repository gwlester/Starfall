<script lang="ts">
	// My colonies, with what they hold and when they next produce.
	import type { Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import type { Game } from '../game.svelte.ts';
	import { loadText } from '../buoys.ts';
	import { PLANET, coord, plural, worksText } from '../text.ts';

	let { g }: { g: Game } = $props();
	const C = $derived(g.view?.colonies || []);
	const ghosts = $derived(g.view?.foresight?.illusions);
	const starColor = (n: string) => (app.art as Json).starColors[g.star(n)?.color] || 'inherit';
</script>

{#each C as c (c.star + c.planet)}
	<div class="col">
		<button class="link" onclick={() => g.openStar(c.star)}><b style="color:{starColor(c.star)}">{c.star}</b></button>
		planet {c.planet + 1}: {PLANET[c.type]}{c.mineral_rich ? ', mineral-rich' : ''}
		{#if c.status === 'held'}<span class="ok">conquered from {g.words!.sideName(c.other)}</span>{/if}
		{#if c.status === 'conquered'}<span class="err">held by {g.words!.sideName(c.other)}</span>{/if}
		<br /><span class="muted">{g.words!.colonyLine(c)}</span>
		{#if c.plague}<br /><span class="err">plague (level {c.plague.level}, {c.plague.left} more turn(s))</span>{/if}
		{#if c.works}<br /><span class="ok">Terraforming: {worksText(c.works)}</span>{/if}
		{#if c.mask}<br /><span class="muted">to others it looks {c.mask}</span>{/if}
		{#if c.assimilated_in != null}<br /><span class={c.status === 'held' ? 'ok' : 'err'}>its people are being won over: {plural(c.assimilated_in, 'more turn')}</span>{/if}
		{#if c.buoys && c.status !== 'conquered'}<br /><span class="muted" data-warehouse>Sensor buoys in the warehouse: {loadText(c.buoys, g.view!.buoys.sizes)}</span>{/if}
		{#if c.swarm_put}<br /><span class="muted">{c.swarm_put} EDP put into the next part of the swarm</span>{/if}
		<br /><span class={g.words!.prodTag(c).due ? 'due' : 'muted'}>{g.words!.prodTag(c).text}</span>
	</div>
{:else}<p class="muted">You have no colonies yet.</p>{/each}
{#if g.view?.buoys?.out.length}
	<div class="col" data-buoy-list><b>Sensor buoys in space</b>: {g.view.buoys.out.length}
		{#each g.view.buoys.out as b, i (i)}<br /><button class="link" onclick={() => (g.ping = b.pos)}>{coord(b.pos)}</button>, sees {plural(b.range, 'unit', 'units')} for {plural(b.left, 'more turn')}{/each}</div>
{/if}
{#if ghosts}
	<div class="col" data-illusions><b>Illusions</b>: {ghosts.used} of {ghosts.most}, fleets and colonies together
		{#each ghosts.colonies as c (c.star + c.planet)}<br /><button class="link" onclick={() => g.openStar(c.star)}><b style="color:{starColor(c.star)}">{c.star}</b></button> planet {c.planet + 1} looks like a {c.look} colony of yours{/each}</div>
{/if}

<style>
	.col { margin: 6px 0; }
	.link { background: none; border: 0; padding: 0; font: inherit; cursor: pointer; }
	.due { color: var(--accent); font-weight: 600; }
</style>
