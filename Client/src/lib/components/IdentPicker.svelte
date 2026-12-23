<script lang="ts">
	// Race or Human (own name and color), used when joining a game and changing your seat.
	import type { Json } from '#lib/api.ts';
	import type { Ident } from '#lib/lobby.ts';
	let { sides, taken = [], value = $bindable() }: { sides: Json[]; taken?: string[]; value: Ident } = $props();
</script>

<span class="ident">
	<select aria-label="race" bind:value={value.race}>
		<option value={null}>race: any free one</option>
		{#each sides as s (s.id)}
			<option value={s.id} disabled={taken.includes(s.id) && value.race !== s.id}>{s.name}{taken.includes(s.id) ? ' (taken)' : ''}</option>
		{/each}
		<option value="human">Human (your own name and color)</option>
	</select>
	{#if value.race === 'human'}
		<input aria-label="your people's name" placeholder="your people's name" maxlength="24" bind:value={value.name} />
		<input aria-label="your color (not a race's color, not gray)" type="color" bind:value={value.color} />
	{/if}
</span>

<style>
	.ident { display: inline-flex; gap: 6px; flex-wrap: wrap; align-items: center; }
	input[type='color'] { padding: 0 2px; width: 3em; height: 2.1em; }
</style>
