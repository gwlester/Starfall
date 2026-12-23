<script lang="ts">
	// A searchable list of help topics, grouped by section. The caller passes only the topics the reader may see.
	import { app } from '#lib/app.svelte.ts';
	import { SECTIONS, search, type Topic } from './topics.ts';

	let { topics, open = null }: { topics: Topic[]; open?: string | null } = $props();
	let q = $state('');
	const shown = $derived(search(topics, q));
	const groups = $derived(SECTIONS.map((s) => ({ s, list: shown.filter((t) => t.section === s) })).filter((x) => x.list.length));
	const body = (t: Topic) => t.body.replaceAll('{session}', String(app.sessionMinutes));
</script>

<input class="q" type="search" bind:value={q} placeholder="Search help" aria-label="Search help" />
{#each groups as { s, list } (s)}
	<h3>{s}</h3>
	{#each list as t (t.id)}
		<details id="help-{t.id}" data-topic={t.id} open={!!q || open === t.id}>
			<summary>{t.title}</summary>
			<div class="body">{@html body(t)}</div>
		</details>
	{/each}
{:else}<p class="muted">Nothing matches "{q}".</p>{/each}

<style>
	.q { width: 100%; max-width: 420px; margin: 4px 0 6px; }
	h3 { margin: 14px 0 4px; }
	details { border-bottom: 1px solid var(--border); padding: 6px 0; }
	summary { cursor: pointer; font-weight: 600; }
	.body { padding: 4px 0 2px 1em; line-height: 1.45; }
	.body :global(p) { margin: 6px 0; }
	.body :global(ul), .body :global(ol) { margin: 6px 0; padding-left: 1.3em; }
	.body :global(li) { margin: 3px 0; }
</style>
