<script lang="ts">
	// A question with a few answers, over everything else. Escape is the same as Cancel.
	import type { Snippet } from 'svelte';

	let { title, answers, busy = false, error = '', onclose, children }: {
		title: string;
		/** The first is the one most will want. */
		answers: { say: string; run: () => void }[];
		busy?: boolean;
		error?: string;
		onclose: () => void;
		children: Snippet;
	} = $props();
	const id = $props.id();
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && !busy && onclose()} />
<div class="overlay" role="presentation">
	<div class="ask" role="alertdialog" aria-modal="true" aria-labelledby="{id}t" aria-describedby="{id}d">
		<h2 id="{id}t">{title}</h2>
		<p id="{id}d">{@render children()}</p>
		{#if error}<p class="err" role="alert">{error}</p>{/if}
		<div class="row">
			{#each answers as a, i (a.say)}
				<!-- svelte-ignore a11y_autofocus -->
				<button class={{ primary: !i }} autofocus={!i} disabled={busy} onclick={a.run}>{a.say}</button>
			{/each}
			<button disabled={busy} onclick={onclose}>Cancel</button>
		</div>
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 60; display: flex; align-items: center; justify-content: center; }
	.ask { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(440px, 94vw); max-height: 92vh; overflow: auto; }
	h2 { margin: 0 0 6px; font-size: 1.1em; }
	.row { display: flex; flex-wrap: wrap; gap: 8px; }
</style>
