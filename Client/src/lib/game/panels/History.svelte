<script lang="ts">
	// What happened each turn, newest first; press a turn to open it.
	import type { Json } from '#lib/api.ts';
	import type { Game } from '../game.svelte.ts';
	import ReportLines from '../ReportLines.svelte';

	let { g }: { g: Game } = $props();
	const turns = $derived((g.report?.turns || []).map((t: Json) => ({ turn: t.turn, lines: g.words ? g.words.reportItems(t.events) : [] })));
	const open = new Set<number>();
</script>

{#each turns as t (t.turn)}
	<details class="turn" open={open.has(t.turn)} ontoggle={(e) => (e.currentTarget.open ? open.add(t.turn) : open.delete(t.turn))}>
		<summary>Turn {t.turn} <span class="muted">({t.lines.length ? t.lines.length + (t.lines.length > 1 ? ' items' : ' item') : 'quiet'})</span></summary>
		<ReportLines items={t.lines} />
	</details>
{:else}<p class="muted">Nothing yet. Reports of each turn show here.</p>{/each}

<style>
	.turn { margin: 4px 0; border-top: 1px solid var(--border); padding-top: 3px; }
	.turn summary { cursor: pointer; color: var(--accent); }
</style>
