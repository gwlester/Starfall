<script lang="ts">
	// What a fleet is made of: a picture, the number and the name of each ship type.
	import Pic from './Pic.svelte';
	import { nice } from './text.ts';
	let { ships, color }: { ships: Record<string, number>; color: string } = $props();
	const list = $derived(Object.entries(ships));
</script>

{#each list as [t, n], i (t)}<span class="s"><Pic ship={t} {color} /> {n} {nice(t.replace('_cet', ''))}{i < list.length - 1 ? ',' : ''}</span>{' '}{/each}

<style>
	.s { white-space: nowrap; }
</style>
