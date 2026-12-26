<script lang="ts">
	// What a fleet is made of: a picture, the number and the name of each ship type.
	import Pic from './Pic.svelte';
	import { aboard, nice } from './text.ts';
	let { ships, color, loads = null }: { ships: Record<string, number>; color: string; /** people in each transport, of a fleet of mine */ loads?: Record<string, number[]> | null } = $props();
	const list = $derived(Object.entries(ships));
</script>

{#each list as [t, n], i (t)}<span class="s"><Pic ship={t} {color} /> {n} {nice(t.replace('_cet', ''))}{i < list.length - 1 ? ',' : ''}</span>{' '}{/each}{#if loads}<span class="s">({aboard({ ships, loads })} million aboard)</span>{/if}

<style>
	.s { white-space: nowrap; }
</style>
