<script lang="ts">
	// What happened in the turns this player has not seen yet, my losses first. It opens by itself when a turn has been played.
	import type { Game } from './game.svelte.ts';
	import ReportLines from './ReportLines.svelte';

	let { g }: { g: Game } = $props();
	const news = $derived(g.news), many = $derived(news.length > 1);
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && g.dismissNews()} />
<div class="overlay" role="presentation">
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="newsTitle" data-turn-report>
		<h2 id="newsTitle">What happened in {many ? `turns ${news.at(-1)!.turn} to ${news[0].turn}` : `turn ${news[0].turn}`}</h2>
		<div class="body">
			{#each news as t (t.turn)}
				{#if many}<h3>Turn {t.turn}</h3>{/if}
				{#if t.losses.ships.length || t.losses.colonies.length}
					<div class="lost" data-lost>
						<b>You lost</b>
						<ul>{#each [...t.losses.colonies, ...t.losses.ships] as x (x)}<li>{x}</li>{/each}</ul>
					</div>
				{/if}
				{#if t.losses.small.length}<div class="less" data-lost-small><b>Smaller losses:</b> {t.losses.small.join('; ')}.</div>{/if}
				<ReportLines items={t.items} />
			{/each}
		</div>
		<div class="foot">
			<!-- svelte-ignore a11y_autofocus -->
			<button class="primary" autofocus onclick={() => g.dismissNews()}>Dismiss</button>
			<span class="muted">The History panel keeps every turn.</span></div>
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { display: flex; flex-direction: column; background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(640px, 96vw); max-height: 92vh; box-sizing: border-box; }
	.body { overflow: auto; min-height: 0; }
	h2 { margin: 0 0 8px; font-size: 1.1em; }
	h3 { margin: 12px 0 4px; }
	h3:first-child { margin-top: 0; }
	.lost { border: 2px solid var(--err); border-radius: 8px; padding: 6px 10px; margin-bottom: 8px; color: var(--err); }
	.lost ul { margin: 4px 0 0; padding-left: 20px; }
	.less { border: 1px dotted var(--err); border-radius: 8px; padding: 4px 10px; margin-bottom: 8px; }
	.foot { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; padding-top: 10px; }
</style>
