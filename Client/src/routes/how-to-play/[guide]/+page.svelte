<script lang="ts">
	import { resolve } from '$app/paths';
	import Seo from '#lib/components/Seo.svelte';
	import { GUIDES, topicsOf } from '#lib/help/guides.ts';
	import { NAME, ORIGIN } from '#lib/site.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const g = $derived(data.g), topics = $derived(topicsOf(g)), i = $derived(GUIDES.findIndex((x) => x.slug === g.slug));
	const before = $derived(GUIDES[i - 1]), after = $derived(GUIDES[i + 1]);
	const crumb = (position: number, name: string, item: string) => ({ '@type': 'ListItem', position, name, item: ORIGIN + item });
</script>

<Seo title="{g.title} · How to play {NAME}" description="{NAME}: {g.description}" path="/how-to-play/{g.slug}"
	facts={{ '@type': 'BreadcrumbList', itemListElement: [crumb(1, NAME, '/'), crumb(2, 'How to play', '/how-to-play'), crumb(3, g.title, `/how-to-play/${g.slug}`)] }} />

<main class="read">
	<p class="muted"><a href={resolve('/how-to-play')}>How to play</a> › {g.title}</p>
	<h1>{g.title}</h1>
	<p>{g.intro}</p>
	<ul class="toc">{#each topics as t (t.id)}<li><a href="#{t.id}">{t.title}</a></li>{/each}</ul>
	{#each topics as t (t.id)}
		<section id={t.id}>
			<h2>{t.title}</h2>
			{#if t.option}<p class="muted">An optional rule: a game has it if its creator chose it.</p>{/if}
			{@html t.body}
		</section>
	{/each}
	<p class="next">{#if before}<a href={resolve('/how-to-play/[guide]', { guide: before.slug })}>← {before.title}</a>{/if}
		<a href={resolve('/')}>Try the tutorial</a>
		{#if after}<a href={resolve('/how-to-play/[guide]', { guide: after.slug })}>{after.title} →</a>{/if}</p>
</main>

<style>
	.read { max-width: 50rem; margin: 0 auto; line-height: 1.55; }
	.read section { scroll-margin-top: 10px; }
	.read section h2 { text-transform: none; font-size: 1.2em; letter-spacing: 0; margin-top: 1.6em; }
	.read :global(li) { margin: 4px 0; }
	.read :global(table) { border-collapse: collapse; margin: 8px 0; display: block; overflow-x: auto; }
	.read :global(th), .read :global(td) { text-align: left; vertical-align: top; padding: 5px 12px 5px 0; border-bottom: 1px solid var(--border); }
	.next { display: flex; flex-wrap: wrap; gap: 8px 24px; justify-content: space-between; margin-top: 2em; padding-top: 10px; border-top: 1px solid var(--border); }
</style>
