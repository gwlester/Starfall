<script lang="ts">
	// The research paths: owned, being paid for, available and locked techs.
	import type { Game } from '../game.svelte.ts';
	import Tracks from '../Tracks.svelte';
	import { paths } from '../tracks.ts';
	import { SPECIES, nice, plagueText } from '../text.ts';

	let { g }: { g: Game } = $props();
	const R = $derived(g.view?.research);
</script>

{#if !R}<p class="muted">None</p>{:else}
	<p class="muted">{R.owned.length} owned.{R.conquered_techs?.length ? ` Usable at conquered colonies, research half price: ${R.conquered_techs.map(nice).join(', ')}.` : ''}</p>
	{#if g.view.plagues?.hand.length}
		<h3>Plagues you hold</h3>
		<ul data-plagues>{#each g.view.plagues.hand as p (p.id)}<li>{plagueText(p)}</li>{/each}</ul>
		<p class="muted">Bring any ship to a star where they live, open the star and choose <b>Release</b>.</p>
	{/if}
	{#if g.view.plagues && Object.keys(g.view.plagues.chance).length}
		<p class="muted">Chance that a project works now: {Object.entries(g.view.plagues.chance).map(([k, n]) => `${SPECIES[k] || k} ${n}%`).join(', ')}.</p>
	{/if}
	<Tracks {g} list={paths(R)} at="card" />
{/if}

<style>
	ul { margin: 2px 0; padding-left: 20px; }
	h3 { margin: 10px 0 2px; }
</style>
