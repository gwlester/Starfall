<script lang="ts">
	import { resolve } from '$app/paths';
	import Seo from '#lib/components/Seo.svelte';
	import { GUIDES } from '#lib/help/guides.ts';
	import { NAME } from '#lib/site.ts';
</script>

<Seo title="How to play {NAME}: rules and guides" path="/how-to-play"
	description="The rules of {NAME}, a turn-based space strategy game: exploring, settling, production, research, battles, and the optional rules." />

<main class="read">
	<h1>How to play {NAME}</h1>
	<p>The quickest way to learn is the tutorial on the <a href={resolve('/')}>front page</a>: short practice games that show you what to do, with no account needed. These pages are for looking things up.</p>
	<div class="cards">
		{#each GUIDES as g (g.slug)}
			<section class="card"><h2><a href={resolve('/how-to-play/[guide]', { guide: g.slug })}>{g.title}</a></h2><p>{g.intro}</p></section>
		{/each}
	</div>
</main>

<style>
	.read { max-width: 70rem; margin: 0 auto; }
	.card h2 { margin-top: 0; border: 0; text-transform: none; font-size: 1.1em; letter-spacing: 0; }
	.card p { margin: 0; }
</style>
