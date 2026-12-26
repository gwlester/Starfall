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
<div class="groups">
{#each groups as { s, list } (s)}
	<details class="section" data-section={s} open={!!q || list.some((t) => t.id === open)}>
		<summary><h3>{s}</h3> <span class="muted">({list.length})</span></summary>
		{#each list as t (t.id)}
			<details class="topic" id="help-{t.id}" data-topic={t.id} open={!!q || open === t.id}>
				<summary>{t.title}</summary>
				<div class="body">{@html body(t)}</div>
			</details>
		{/each}
	</details>
{:else}<p class="muted">Nothing matches "{q}".</p>{/each}
</div>

<style>
	.q { width: 100%; max-width: 420px; margin: 4px 0 6px; }
	.groups { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 30rem), 1fr)); gap: 0 32px; align-items: start; }
	.section { margin-top: 6px; min-width: 0; }
	.section > summary { cursor: pointer; padding: 8px 0 4px; }
	.section > summary h3 { display: inline; margin: 0; }
	.section[open] > summary { border-bottom: 1px solid var(--border); }
	.topic { border-bottom: 1px solid var(--border); padding: 6px 0 6px 1em; }
	.topic > summary { cursor: pointer; font-weight: 600; }
	.body { padding: 4px 0 2px 1em; line-height: 1.45; }
	.body :global(p) { margin: 6px 0; }
	.body :global(ul), .body :global(ol) { margin: 6px 0; padding-left: 1.3em; }
	.body :global(li) { margin: 3px 0; }
	.body :global(table) { border-collapse: collapse; margin: 6px 0; }
	.body :global(th), .body :global(td) { text-align: left; vertical-align: top; padding: 5px 12px 5px 0; border-bottom: 1px solid var(--border); overflow-wrap: break-word; }
	.body :global(pre) { overflow-x: auto; font-size: 0.85em; background: var(--panel); border: 1px solid var(--border); border-radius: 6px; padding: 6px 8px; }
</style>
