<script lang="ts">
	// A player's race emblem in their color (R40-7: shapes alongside colors, for color-blind players).
	import { app } from '#lib/app.svelte.ts';
	import type { Json } from '#lib/api.ts';
	import { RACES } from '#lib/art/sets.js';
	let { race, color, size = 16 }: { race: string | null | undefined; color: string; size?: number } = $props();
	const html = $derived(RACES.includes(race || '') ? (app.art as Json).emblem(race, color, size) : '');
</script>

{#if html}<span class="emb" aria-hidden="true">{@html html}</span>{:else}<span class="dot" style="background:{color};width:{size * 0.65}px;height:{size * 0.65}px" aria-hidden="true"></span>{/if}

<style>
	.emb { display: inline-block; vertical-align: middle; line-height: 0; }
	.emb :global(svg) { display: block; }
	.dot { display: inline-block; border-radius: 50%; vertical-align: middle; border: 1px solid #0008; }
</style>
