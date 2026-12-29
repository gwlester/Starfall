<script lang="ts">
	// The sentences of one turn's report; those that tell of a loss of mine stand out.
	import type { ReportItem } from './text.ts';

	let { items }: { items: ReportItem[] } = $props();
</script>

{#each items as l, j (j)}<div class={['line', l.loss ?? 'muted']} data-loss={l.loss}>{l.text}</div>{:else}<div class="muted">Nothing happened.</div>{/each}

<style>
	.line { margin: 2px 0; }
	.great, .small { padding-left: 6px; border-left: 3px solid var(--err); }
	.great { color: var(--err); font-weight: 600; }
	.small { border-left-style: dotted; }
</style>
