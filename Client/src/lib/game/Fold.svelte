<script lang="ts">
	// A section that folds. What the player opened or closed stays that way while the game is on screen.
	import type { Snippet } from 'svelte';
	import type { Game } from './game.svelte.ts';

	let { g, id, start = false, line, children }: {
		g: Game;
		id: string;
		/** Open before the player touched it. */
		start?: boolean;
		/** The line that is always there. */
		line: Snippet;
		children: Snippet;
	} = $props();
</script>

<details class="fold" data-fold={id} open={g.isOpen(id, start)} ontoggle={(e) => g.fold(id, e.currentTarget.open, start)}>
	<summary>{@render line()}</summary>
	<div class="in">{@render children()}</div>
</details>

<style>
	.fold { margin: 4px 0; }
	summary { cursor: pointer; padding: 3px 0; }
	.fold :global(h3) { display: inline; margin: 0; font-size: 1em; }
	.in { padding-left: 12px; }
</style>
