<script lang="ts">
	// Every star I have explored and what is there.
	import type { Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import type { Game } from '../game.svelte.ts';
	import { coord, planetText } from '../text.ts';

	let { g }: { g: Game } = $props();
	const S = $derived(g.view?.systems || []);
	const line = (s: Json) => s.planets.length ? s.planets.map((p: Json) => planetText(p) + (p.colony ? ` [${g.words!.sideName(p.colony.owner)}${p.colony.population != null ? ', ' + p.colony.population + ' million' : ''}]` : '')).join('; ') : 'no planets';
</script>

{#each S as s (s.name)}
	<div class="sys"><button class="link" onclick={() => g.openStar(s.name)}><b style="color:{(app.art as Json).starColors[s.color]}">{s.name}</b></button>
		<span class="muted">{coord(g.star(s.name)?.pos || [0, 0])}</span>: {line(s)}</div>
{:else}<p class="muted">None yet.</p>{/each}

<style>
	.sys { margin: 3px 0; }
	.link { background: none; border: 0; padding: 0; font: inherit; cursor: pointer; }
</style>
