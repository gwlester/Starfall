<script lang="ts">
	// The lobby: announcements, your games, games you can join, and (with the view role) the others.
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import { goto } from '$app/navigation';
	import { app } from '#lib/app.svelte.ts';
	import { api, type Json } from '#lib/api.ts';
	import { gameState, seatLabel, when } from '#lib/lobby.ts';

	let L = $state<Json | null>(null), notices = $state<Json[]>([]), error = $state('');

	async function load() {
		try {
			const [g, n] = await Promise.all([api('/api/games'), api('/api/notices')]);
			L = g;
			notices = n.notices || [];
		} catch (e) {
			error = (e as Error).message;
		}
	}
	onMount(load);
	$effect(() => { void app.dev; load(); });      // another test user picked: reload

	async function tutorial(restart: boolean) {
		if (restart && !confirm('Start the tutorial again from the beginning?')) return;
		const r = await api('/api/tutorial', { restart });
		if (r.ok) await goto(resolve('/play/[id]', { id: r.id }));
		else error = (r.errors || [r.error]).join('; ');
	}
	async function dismiss(id: number) {
		await api('/api/notices/dismiss', { id });
		notices = notices.filter((n) => n.id !== id);
	}
	const sections = $derived(L ? [
		{ title: 'Your games', list: L.mine, empty: 'None yet.' },
		{ title: 'Open games you can join', list: L.open, empty: 'None right now.' },
		...(app.can('view') || app.can('admin') ? [{ title: 'Other games', list: L.others, empty: 'None.' }] : [])
	] : []);
</script>

<main>
	{#if error}<p class="err">{error}</p>{/if}
	{#if notices.length}
		<h2>Announcements ({notices.length})</h2>
		{#each notices as n (n.id)}
			<div class="card notice">
				<span class="grow"><span class="muted">{when(n.time)}</span> {n.text}</span>
				{#if n.game}<a href={resolve('/play/[id]', { id: n.game })}>Open game</a>{/if}
				<button onclick={() => dismiss(n.id)}>Dismiss</button>
			</div>
		{/each}
	{/if}
	<div class="card learn">
		{#if L?.mine.some((x: Json) => x.tutorial)}
			<b>Tutorial</b> <span class="muted">a practice game that shows you how to play</span>
			<div class="row"><button class="primary" onclick={() => tutorial(false)}>Continue the tutorial</button>
				<button onclick={() => tutorial(true)}>Start it again</button></div>
		{:else}
			<b>New to Starfall?</b> <span class="muted">A short practice game shows you how to play, step by step.</span>
			<div class="row"><button class="primary" onclick={() => tutorial(false)}>Learn to play</button></div>
		{/if}
	</div>
	<div class="row">
		{#if app.can('creator')}
			<a class="button primary" href={resolve('/create')}>Create a game</a>
		{:else}
			<span class="muted">Ask an admin for the creator role to create games.</span>
		{/if}
	</div>
	{#if !L && !error}<p class="muted">Loading games…</p>{/if}
	{#each sections as s (s.title)}
		<h2>{s.title} ({s.list.length})</h2>
		{#each s.list as g (g.id)}
			<div class="card" data-game={g.name}>
				<b>{g.name}</b>
				<span class="muted">by {g.creator} · {gameState(g)}{g.visibility === 'invite' ? ' · invitation only' : ''}{g.deadline_days ? ` · ${g.deadline_days}-day turns` : ' · no deadline'}</span>
				{#if g.status === 'running' && g.me}
					· {#if g.my_move}<span class="due">your move</span>{:else}<span class="muted">waiting for others</span>{/if}
				{/if}
				{#if g.unread}· <span class="due" title="unread chat">💬 {g.unread} new</span>{/if}
				<div>
					{#each g.seats as seat, i (i)}
						<span class="seat" style:border-color={seat.color || null}>{seatLabel(seat)}{seat.side ? ` · ${seat.side}` : ''}</span>
					{/each}
				</div>
				<div class="row">
					{#if g.status !== 'lobby' && g.me}<a href={resolve('/play/[id]', { id: g.id })}>Play</a>{/if}
					<a href={resolve('/games/[id]', { id: g.id })}>Details</a>
				</div>
			</div>
		{:else}
			<div class="muted">{s.empty}</div>
		{/each}
	{/each}
</main>

<style>
	.notice { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
	.grow { flex: 1; }
	.button { display: inline-block; padding: 6px 12px; border-radius: 6px; text-decoration: none; }
	.button.primary { background: var(--accent); color: var(--bg); font-weight: 600; }
</style>
