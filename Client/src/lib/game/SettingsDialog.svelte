<script lang="ts">
	// The game's settings, from inside the game.
	import GameSettings from '#lib/components/GameSettings.svelte';
	import Markdown from '#lib/components/Markdown.svelte';
	import { api } from '#lib/api.ts';
	import { onMount } from 'svelte';
	import type { Game } from './game.svelte.ts';

	let { g, onclose }: { g: Game; onclose: () => void } = $props();
	const G = $derived(g.view?.game || {});
	let about = $state('');
	onMount(() => { if (!G.tutorial) api(`/api/games/${g.id}`, undefined, { background: true }).then((r) => (about = r.description || ''), () => {}); });
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onclose()} />
<div class="overlay" role="presentation" onclick={(e) => e.target === e.currentTarget && onclose()}>
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="setTitle">
		<div class="head"><h2 id="setTitle">Game settings</h2><span class="sp"></span><button onclick={onclose}>Close</button></div>
		{#if G.settings}<GameSettings settings={G.settings} map={G.map} />{:else}<p class="muted">Not known for this game.</p>{/if}
		{#if about}<h2 class="about">Description</h2><div data-description><Markdown text={about} /></div>{/if}
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(680px, 96vw); max-height: 90vh; overflow-y: auto; box-sizing: border-box; }
	.head { display: flex; align-items: center; gap: 10px; }
	.sp { flex: 1; }
	h2 { margin: 0; font-size: 1.1em; }
	.about { margin: 12px 0 6px; }
</style>
