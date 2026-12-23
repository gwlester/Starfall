<script lang="ts">
	// What happened each turn, newest first; the newest turn is open.
	import type { Json } from '#lib/api.ts';
	import type { Game } from '../game.svelte.ts';

	let { g }: { g: Game } = $props();
	const turns = $derived((g.report?.turns || []).map((t: Json) => ({ turn: t.turn, lines: g.words ? g.words.reportLines(t.events) : [] })));
	const open = new Set<number>();
</script>

{#each turns as t, i (t.turn)}
	<details class="turn" open={i === 0 || open.has(t.turn)} ontoggle={(e) => (e.currentTarget.open ? open.add(t.turn) : open.delete(t.turn))}>
		<summary>Turn {t.turn} <span class="muted">({t.lines.length ? t.lines.length + (t.lines.length > 1 ? ' items' : ' item') : 'quiet'})</span></summary>
		{#each t.lines as l, j (j)}<div class="muted line">{l}</div>{:else}<div class="muted">Nothing happened.</div>{/each}
	</details>
{:else}<p class="muted">Nothing yet. Reports of each turn show here.</p>{/each}

<style>
	.turn { margin: 4px 0; border-top: 1px solid var(--border); padding-top: 3px; }
	.turn summary { cursor: pointer; color: var(--accent); }
	.line { margin: 2px 0; }
</style>
