<script lang="ts">
	// A ship type or planet type as the game's look draws it. Always beside its name in words, so screen readers skip it.
	import { app } from '#lib/app.svelte.ts';
	import type { Json } from '#lib/api.ts';
	import { PLANETS, SHIP_TYPES } from '#lib/art/sets.js';
	let { ship, planet, color = '', size = 28 }: { ship?: string; planet?: string; color?: string; size?: number } = $props();
	const type = $derived((ship || '').replace('_cet', '').replace(/^trader_.*/, 'transport').replace('survey_ship', 'scout').replace(/^carrier_.*/, 'carrier'));
	const html = $derived(SHIP_TYPES.includes(type) ? (app.art as Json).ship(type, color, size) : PLANETS.includes(planet || '') ? (app.art as Json).planet(planet, size) : '');
</script>

{#if html}<span class="pic" data-pic={planet || type} aria-hidden="true">{@html html}</span>{/if}

<style>
	.pic { display: inline-block; vertical-align: middle; line-height: 0; flex: none; margin: -4px -2px; }
	.pic :global(svg) { display: block; }
</style>
