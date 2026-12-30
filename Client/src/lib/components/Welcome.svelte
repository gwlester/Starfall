<script lang="ts">
	// The front page for whoever is not signed in: what the game is, and the ways in.
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import SignIn from './SignIn.svelte';
	import { GUIDES } from '#lib/help/guides.ts';
	import { NAME } from '#lib/site.ts';

	let msg = $state(''), busy = $state(false);
	async function tutorial() {
		busy = true;
		msg = await app.startGuest();
		busy = false;
		if (!msg) await goto(resolve('/'));
	}
	const SHOTS = [
		{ src: '/img/map.webp', alt: 'The star map: named stars, dark gas clouds, and fleets on their way', text: 'Plan your moves on the star map.' },
		{ src: '/img/star.webp', alt: 'A star’s card on the map, with its planets, a colony and the fleets there', text: 'See what each star has to offer.' },
		{ src: '/img/production.webp', alt: 'The production window: ships, factories and research to spend on', text: 'Decide what your colonies build and research.' }
	];
</script>

<main class="welcome">
	{#if app.loaded && app.expired}<div id="sign-in"><SignIn tutorial={false} /></div>{/if}
	<section class="hero">
		<div>
			<h1>{NAME}</h1>
			<p class="lead">A free turn-based space strategy game in your browser.</p>
			<p>Lead a small empire out from its home star. Explore the stars around you, settle their planets, research new technology, and fight for what you hold, against friends or AI players.</p>
			<div class="row">
				<button class="primary big" onclick={tutorial} disabled={busy || !app.loaded}>Try the tutorial</button>
				<a class="button big" href="#sign-in">Sign in or create an account</a>
			</div>
			<p class="muted">The tutorial needs no account and no download. Your lessons are kept in this browser for a week after you last play; an account keeps them for good.</p>
			{#if msg}<div class="err" role="alert">{msg}</div>{/if}
		</div>
		<img src={SHOTS[0].src} alt={SHOTS[0].alt} width="1200" height="750" fetchpriority="high" />
	</section>

	<h2>How it plays</h2>
	<div class="facts">
		<section><h3>Everyone moves at once</h3><p>All players give their orders for the same turn. When everybody is done, or time runs out, the turn is played and you see what happened.</p></section>
		<section><h3>At your own pace</h3><p>Take days over each turn in a game with friends, or play a solo game against AI players whenever you like. Real-time games have turns of a few minutes.</p></section>
		<section><h3>Alone or together</h3><p>2 to 4 empires on the standard map, and up to 12 on larger ones. AI players at four levels can take any seat.</p></section>
		<section><h3>Your choice of rules</h3><p>Start with the basic game. Then add what you like: wormholes, trade, terraforming, cloaking, carriers, sensor buoys and more.</p></section>
		<section><h3>Real stars</h3><p>Play among made-up stars, or on maps made from star catalogs: the Sun’s neighbors, the Pleiades, Orion.</p></section>
		<section><h3>On any screen</h3><p>It runs in the browser on a computer, tablet or phone, and can be installed like an app.</p></section>
	</div>

	<div class="shots">
		{#each SHOTS.slice(1) as s (s.src)}<figure><img src={s.src} alt={s.alt} width="1200" height="750" loading="lazy" /><figcaption>{s.text}</figcaption></figure>{/each}
	</div>

	<h2>How to play</h2>
	<ul class="guides">{#each GUIDES as g (g.slug)}<li><a href={resolve('/how-to-play/[guide]', { guide: g.slug })}>{g.title}</a></li>{/each}</ul>

	<h2>What it costs</h2>
	<p>Playing is free: join as many games as you like, and create one new game a week. A <a href={resolve('/subscribe')}>subscription</a> adds extras such as real-time games and bigger ones.</p>

	{#if !(app.loaded && app.expired)}<div id="sign-in">{#if app.loaded}<SignIn tutorial={false} />{:else}<h2>Sign in</h2><p class="muted">Loading…</p>{/if}</div>{/if}
</main>

<style>
	.welcome { max-width: 76rem; margin: 0 auto; }
	.welcome h2 { margin-top: 2em; }
	.hero { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 26rem), 1fr)); gap: 20px 32px; align-items: center; padding: 18px 0; }
	h1 { font-size: 2.6em; line-height: 1.1; margin: 0 0 8px; }
	.lead { font-size: 1.3em; margin: 0 0 10px; }
	.big { padding: 10px 16px; font-size: 1.05em; }
	img { display: block; width: 100%; height: auto; border: 1px solid var(--border); border-radius: 8px; }
	.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr)); gap: 4px 28px; }
	.facts h3 { margin: 10px 0 2px; }
	.facts p { margin: 0; }
	.shots { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 26rem), 1fr)); gap: 20px; margin-top: 24px; }
	figure { margin: 0; }
	figcaption { margin-top: 6px; color: var(--muted); }
	.guides { columns: 16rem; padding-left: 1.2em; }
	.guides li { margin: 4px 0; }
</style>
