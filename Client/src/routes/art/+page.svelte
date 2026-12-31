<script lang="ts">
	// @ts-nocheck -- the art set samples (R41), the same drawings the game uses.
	import { page } from '$app/state';
	import { onMount } from 'svelte';
	import { ART_SETS } from '#lib/art/sets.js';
	import { section } from '#lib/art/samples.js';
	import { themeArt } from '#lib/art/theme.ts';
	import { api } from '#lib/api.ts';
	const only = $derived(page.url.searchParams.get('set'));
	let theme = $state(null);
	onMount(async () => {                       // ?set=theme:<id>: a creator's theme (cleaned by the server)
		if (only?.startsWith('theme:')) {
			const r = await api(`/api/themes/${only.slice(6)}`);
			if (r.theme) theme = themeArt({ ...r.theme, id: only.slice(6) });
		}
	});
	const html = $derived(theme ? section(theme) : ART_SETS.filter((a) => !only || a.id === only).map(section).join(''));
</script>

<svelte:head><title>Sun Barons art sets</title></svelte:head>
<h1 class="title">Sun Barons art sets</h1>
<div class="samples">{@html html}</div>

<style>
	h1 { margin: 10px 14px 6px; }
	.samples { background: #222; }
	.samples :global(.set) { padding: 18px 22px 24px; }
	.samples :global(.set h2) { margin: 0 0 4px; font-weight: 600; }
	.samples :global(.grid) { display: grid; grid-template-columns: 640px 1fr; gap: 18px; align-items: start; }
	.samples :global(.map) { border-radius: 6px; overflow: hidden; line-height: 0; }
	.samples :global(.row) { display: flex; flex-wrap: wrap; gap: 10px; margin: 6px 0 12px; }
	.samples :global(.tile) { display: flex; flex-direction: column; align-items: center; font-size: 11px; width: 62px; gap: 2px; text-align: center; }
	.samples :global(h3) { font-size: 12px; text-transform: uppercase; letter-spacing: .08em; margin: 10px 0 2px; font-weight: 600; }
	.samples :global(.card) { border: 1px solid; border-radius: 6px; padding: 10px 12px; font-size: 13px; line-height: 1.45; max-width: 420px; }
	.samples :global(.btn) { display: inline-block; padding: 4px 10px; border-radius: 4px; margin: 6px 6px 0 0; font-size: 12px; }
</style>
