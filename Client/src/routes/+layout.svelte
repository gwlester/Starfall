<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page, updated } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import AgreeTerms from '#lib/components/AgreeTerms.svelte';
	import Banner from '#lib/components/Banner.svelte';
	import Feedback from '#lib/game/Feedback.svelte';
	import NeedSubscription from '#lib/components/NeedSubscription.svelte';
	import Waiting from '#lib/components/Waiting.svelte';
	import SignIn from '#lib/components/SignIn.svelte';
	import Seo from '#lib/components/Seo.svelte';
	import Welcome from '#lib/components/Welcome.svelte';
	import { ABOUT, NAME, ORIGIN, TAGLINE } from '#lib/site.ts';
	import type { LayoutProps } from './$types';
	import type { Json } from '#lib/api.ts';

	let { children }: LayoutProps = $props();
	let error = $state(''), feedback = $state(false);

	let swNew = $state(false);
	onMount(() => {
		app.load().catch((e: Error) => (error = String(e.message || e)));
		// A new version of the app took over from the copy kept on the device: right after opening, just reload;
		// later, offer it (a reload could lose something being typed).
		if (!('serviceWorker' in navigator)) return;
		const had = !!navigator.serviceWorker.controller, opened = Date.now();
		navigator.serviceWorker.addEventListener('controllerchange', () => {
			if (!had) return;
			if (Date.now() - opened < 15_000) location.reload();
			else swNew = true;
		});
	});

	// The art set's colors and font as CSS variables (R41-1: a set is the whole look).
	$effect(() => {
		const u = app.art.ui, s = document.documentElement.style;
		const v: Record<string, string> = { bg: u.bg, panel: u.panel, border: u.border, text: u.text, muted: u.muted, accent: u.accent,
			ok: u.ok, err: u.err, button: u.button, 'button-text': u.buttonText, font: app.art.font, scale: app.scale };
		for (const [k, x] of Object.entries(v)) s.setProperty('--' + k, x);
		document.documentElement.style.colorScheme = ((app.art as Json).light ?? app.art.id === 'parchment') ? 'light' : 'dark';
	});
	$effect(() => { if (app.loaded || error) document.documentElement.classList.remove('known'); });      // (app.html)
	const guides = $derived(page.route.id?.startsWith('/how-to-play') ?? false);      // public, ready-made: they need nothing from the server
	const home = $derived(page.route.id === '/');
	const title = $derived(app.startedGame ? `▶ ${app.startedGame} has started!` : home && !app.me ? `${NAME}: ${TAGLINE}` : NAME);
	$effect(() => { if (page.route.id && !guides) document.title = title; });      // (a page with a title of its own leaves it behind)
	const inGame = $derived(page.route.id?.startsWith('/play') ?? false);
	const guestOk = $derived(['/', '/help', '/art', '/privacy', '/license', '/terms', '/play/[id]', '/auth/callback', '/subscribe'].includes(page.route.id ?? ''));      // pages a guest may use
	const open = $derived(['/art', '/help', '/privacy', '/license', '/terms', '/auth/callback', '/subscribe'].includes(page.route.id ?? ''));      // pages anyone may see without signing in
</script>

<svelte:head>
	<title>{title}</title>
</svelte:head>
{#if home && !app.me}
	<Seo title="{NAME}: {TAGLINE}" description={ABOUT} path="/"
		facts={{ '@type': ['VideoGame', 'WebApplication'], name: NAME, url: ORIGIN + '/', description: ABOUT, image: `${ORIGIN}/img/preview.png`, genre: ['Strategy', 'Turn-based strategy', 'Space'],
			gamePlatform: 'Web browser', applicationCategory: 'GameApplication', operatingSystem: 'Any', playMode: ['SinglePlayer', 'MultiPlayer'], numberOfPlayers: { '@type': 'QuantitativeValue', minValue: 1, maxValue: 12 },
			offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' } }} />
{/if}

{#if updated.current || swNew}
	<div class="update" role="status">A new version of Sun Barons is ready. <button onclick={() => location.reload()}>Reload</button></div>
{/if}
{#if app.cloud.stage === 'test'}
	<div class="update" role="note">This is the test site. Games and settings here are only for trying things out.</div>
{/if}
{#if !inGame}
	<header>
		<a class="brand" href={resolve('/')}>Sun Barons</a>
		<nav aria-label="Main">{#if app.me}<a href={resolve('/')} aria-current={page.route.id === '/' ? 'page' : undefined}>{app.guest ? 'Lessons' : 'Games'}</a>{/if}{#if app.me && !app.guest}<a href={resolve('/maps')} aria-current={page.route.id === '/maps' ? 'page' : undefined}>Maps</a>{/if}{#if app.me && !app.guest}<a href={resolve('/themes')} aria-current={page.route.id === '/themes' ? 'page' : undefined}>Themes</a>{/if}{#if !app.me}<a href={resolve('/how-to-play')} aria-current={guides ? 'page' : undefined}>How to play</a>{/if}<a href={resolve('/help')} aria-current={page.route.id === '/help' ? 'page' : undefined}>Help</a>{#if app.me && !app.guest && !app.needTerms}<button class="link" onclick={() => (feedback = true)}>Feedback</button>{/if}</nav>
		<span class="sp"></span>
		{#if app.devUsers.length}
			<select aria-label="Dev mode: act as a test user" value={app.dev} onchange={(e) => app.setDev(e.currentTarget.value)}>
				<option value="">(signed-in user)</option>
				{#each app.devUsers as u (u)}<option>{u}</option>{/each}
			</select>
		{/if}
		{#if app.me}
			<span class="muted" title="signs in as {app.me.name}">{app.me.display || app.me.name}{app.dev ? ' (dev)' : ''}</span>
			{#if !app.guest}<a href={resolve('/messages')} aria-current={page.route.id === '/messages' ? 'page' : undefined}>Messages</a>{/if}
			{#if app.can('admin')}<a href={resolve('/admin')}>Admin</a>{/if}
			{#if app.guest}<button onclick={() => confirm('Leave? As a guest you cannot come back to your lessons.') && app.signOut()}>Leave</button>
			{:else if !app.dev}<a href={resolve('/account')}>Account</a>
				<button onclick={() => app.signOut()}>Sign out</button>{/if}
		{/if}
	</header>
{/if}

<NeedSubscription />
{#if app.me && !app.guest && !app.needTerms}<Waiting />{/if}
{#if feedback && !inGame}<Feedback onclose={() => (feedback = false)} />{/if}
{#if guides}
	{@render children()}
{:else if error}
	<main><p class="err">{error}</p></main>
{:else if home && !app.me}
	<!-- Ready-made too. Whoever was signed in sees "Loading" instead until their games are there (.known: app.html). -->
	<div class="known-hide"><Welcome /></div>
	{#if !app.loaded}<div class="known-show"><p class="muted">Loading…</p></div>{/if}
{:else if !app.loaded}
	<main><p class="muted">Loading…</p></main>
{:else if !app.me && !open}
	<main><SignIn /></main>
{:else if app.guest && !guestOk}
	<main><p class="due">As a guest you can do the lessons only. <a href={resolve('/')}>Back to the lessons</a>.</p><SignIn /></main>
{:else if app.needTerms && !open && page.route.id !== '/account'}
	<AgreeTerms />
{:else}
	{#if !inGame && !app.needTerms}<Banner />{/if}
	{@render children()}
{/if}

<style>
	.update { display: flex; gap: 10px; align-items: center; justify-content: center; padding: 6px; background: var(--accent); color: var(--button-text); }
	header { display: flex; gap: 10px; align-items: center; padding: 8px 12px; border-bottom: 1px solid var(--border); flex-wrap: wrap; }
	nav { display: flex; gap: 10px; }
	nav a[aria-current='page'] { font-weight: 700; text-decoration: none; }
	nav .link { background: none; border: 0; padding: 0; font: inherit; color: var(--accent); text-decoration: underline; cursor: pointer; }
	.brand { font-weight: 700; font-size: 1.15em; color: var(--text); text-decoration: none; }
	.sp { flex: 1; }
</style>
