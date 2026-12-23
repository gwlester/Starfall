<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import Banner from '#lib/components/Banner.svelte';
	import SignIn from '#lib/components/SignIn.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
	let error = $state('');

	onMount(() => {
		app.load().catch((e: Error) => (error = String(e.message || e)));
	});

	// The art set's colors and font as CSS variables (R41-1: a set is the whole look).
	$effect(() => {
		const u = app.art.ui, s = document.documentElement.style;
		const v: Record<string, string> = { bg: u.bg, panel: u.panel, border: u.border, text: u.text, muted: u.muted, accent: u.accent,
			ok: u.ok, err: u.err, button: u.button, 'button-text': u.buttonText, font: app.art.font, scale: app.scale };
		for (const [k, x] of Object.entries(v)) s.setProperty('--' + k, x);
		document.documentElement.style.colorScheme = app.art.id === 'parchment' ? 'light' : 'dark';
	});
	const inGame = $derived(page.route.id?.startsWith('/play') ?? false);
	const open = $derived(page.route.id === '/art' || page.route.id === '/help');      // pages anyone may see without signing in
</script>

<svelte:head>
	<title>Starfall</title>
</svelte:head>

{#if !inGame}
	<header>
		<a class="brand" href={resolve('/')}>Starfall</a>
		<nav aria-label="Main">{#if app.me}<a href={resolve('/')} aria-current={page.route.id === '/' ? 'page' : undefined}>Games</a>{/if}<a href={resolve('/help')} aria-current={page.route.id === '/help' ? 'page' : undefined}>Help</a></nav>
		<span class="sp"></span>
		{#if app.devUsers.length}
			<select aria-label="Dev mode: act as a test user" value={app.dev} onchange={(e) => app.setDev(e.currentTarget.value)}>
				<option value="">(signed-in user)</option>
				{#each app.devUsers as u (u)}<option>{u}</option>{/each}
			</select>
		{/if}
		{#if app.me}
			<span class="muted" title="signs in as {app.me.name}">{app.me.display || app.me.name}{app.dev ? ' (dev)' : ''}</span>
			{#if app.can('admin')}<a href={resolve('/admin')}>Admin</a>{/if}
			{#if !app.dev}<a href={resolve('/account')}>Account</a>
				<button onclick={() => app.signOut()}>Sign out</button>{/if}
		{/if}
	</header>
{/if}

{#if error}
	<main><p class="err">{error}</p></main>
{:else if !app.loaded}
	<main><p class="muted">Loading…</p></main>
{:else if !app.me && !open}
	<main><SignIn /></main>
{:else}
	{#if !inGame}<Banner />{/if}
	{@render children()}
{/if}

<style>
	header { display: flex; gap: 10px; align-items: center; padding: 8px 12px; border-bottom: 1px solid var(--border); flex-wrap: wrap; }
	nav { display: flex; gap: 10px; }
	nav a[aria-current='page'] { font-weight: 700; text-decoration: none; }
	.brand { font-weight: 700; font-size: 1.15em; color: var(--text); text-decoration: none; }
	.sp { flex: 1; }
</style>
