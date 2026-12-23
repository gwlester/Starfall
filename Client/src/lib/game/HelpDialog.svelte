<script lang="ts">
	// Help inside a game: only the topics about playing that apply to this game and this reader.
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import HelpTopics from '#lib/help/HelpTopics.svelte';
	import { TOPICS, allowed, inGame } from '#lib/help/topics.ts';
	import type { Game } from './game.svelte.ts';

	let { g, onclose }: { g: Game; onclose: () => void } = $props();
	const topics = $derived(TOPICS.filter((t) => allowed(t, app.helpRoles || [], app.devUsers.length > 0, app.aws ? 'aws' : 'local') && inGame(t, g.view?.game?.options)));
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onclose()} />
<div class="overlay" role="presentation" onclick={(e) => e.target === e.currentTarget && onclose()}>
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="helpTitle">
		<div class="head"><h2 id="helpTitle">Help</h2><span class="sp"></span>
			<a href={resolve('/help')} target="_blank">All help ↗</a> <button onclick={onclose}>Close</button></div>
		<HelpTopics {topics} />
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(680px, 96vw); max-height: 90vh; overflow-y: auto; box-sizing: border-box; }
	.head { display: flex; align-items: center; gap: 10px; }
	.sp { flex: 1; }
	h2 { margin: 0; font-size: 1.1em; }
</style>
