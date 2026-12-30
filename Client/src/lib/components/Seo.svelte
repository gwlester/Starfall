<script lang="ts">
	// What search engines and link previews are told about a public page.
	import { NAME, ORIGIN } from '#lib/site.ts';
	import type { Json } from '#lib/api.ts';

	let { title, description, path, facts }: { title: string; description: string; path: string; facts?: Json } = $props();
	const url = $derived(ORIGIN + path), image = `${ORIGIN}/img/preview.png`;
	const ld = $derived(facts ? `<script type="application/ld+json">${JSON.stringify({ '@context': 'https://schema.org', ...facts }).replaceAll('<', '\\u003c')}${'<'}/script>` : '');
</script>

<svelte:head>
	<title>{title}</title>
	<meta name="description" content={description} />
	<link rel="canonical" href={url} />
	<meta property="og:type" content="website" />
	<meta property="og:site_name" content={NAME} />
	<meta property="og:title" content={title} />
	<meta property="og:description" content={description} />
	<meta property="og:url" content={url} />
	<meta property="og:image" content={image} />
	<meta property="og:image:width" content="1200" />
	<meta property="og:image:height" content="630" />
	<meta property="og:image:alt" content="The {NAME} star map" />
	<meta name="twitter:card" content="summary_large_image" />
	{@html ld}
</svelte:head>
