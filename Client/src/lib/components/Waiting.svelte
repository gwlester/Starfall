<script lang="ts">
	// While you hold a seat in a real-time game that has not started: tells the server every half minute that you are here
	// (whoever is away when the last seat is taken loses their seat), shows what the game waits for, and says so when it starts.
	import { onMount, untrack } from 'svelte';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { api, type Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';

	const EVERY = 30_000, IDLE = 30 * 60_000;
	let waiting = $state<Json[]>([]), started = $state<Json[]>([]), idle = $state(false), closed = $state<string[]>([]);
	let touched = Date.now(), last = '';

	async function ping() {
		idle = Date.now() - touched > IDLE;
		if (idle && waiting.length) return;               // nobody at the keyboard: the server stops counting them as here
		try {
			const r = await api('/api/here', {}, { background: true });
			waiting = r.waiting || [];
			started = r.started || [];
		} catch { return; /* offline: again in half a minute */ }
		const now = JSON.stringify([waiting, started.map((g) => g.id)]);
		if (last && now !== last) app.waitChanged++;
		last = now;
	}
	$effect(() => { void app.joined; untrack(ping); });
	onMount(() => {
		const t = setInterval(() => { if (waiting.length) ping(); }, EVERY);
		return () => clearInterval(t);
	});
	function touch() {
		touched = Date.now();
		if (idle) (idle = false), ping();
	}
	const inGame = $derived(page.route.id?.startsWith('/play') ?? false);
	$effect(() => {                                       // opened: no need to say it again
		const id = page.route.id === '/play/[id]' ? page.params.id : null;
		if (id && started.some((g) => g.id === id) && !closed.includes(id)) closed = [...closed, id];
	});
	const news = $derived(started.filter((g) => !closed.includes(g.id)));
	$effect(() => { app.startedGame = news[0]?.name ?? ''; });      // in the tab's title, for who looks at another tab
</script>

<svelte:window onpointerdown={touch} onpointermove={touch} onkeydown={touch} />

{#each news as g (g.id)}
	<div class="started" role="alert">
		<b>{g.name} has started!</b>
		<a class="go" href={resolve('/play/[id]', { id: g.id })}>Play now</a>
		<button onclick={() => (closed = [...closed, g.id])}>Later</button>
	</div>
{/each}
{#if !inGame}
	{#each waiting as g (g.id)}
		<div class="wait" role="status" data-testid="waiting">
			{#if idle}<b>Are you still there?</b> Move the mouse or tap the page to keep your seat in {g.name}.
			{:else}⏳ <span>Waiting for <a href={resolve('/games/[id]', { id: g.id })}>{g.name}</a>: {g.taken} of {g.seats} seats taken.
				{#if g.auto}<b>Keep Sun Barons open:</b> the game starts when the last seat is taken, and whoever is not on the site then loses their seat.{:else}Its creator starts it.{/if}</span>{/if}
		</div>
	{/each}
{/if}

<style>
	.wait { padding: 6px 12px; border-bottom: 1px solid var(--border); background: color-mix(in srgb, var(--accent) 18%, var(--bg)); }
	.started { position: fixed; z-index: 60; top: 12px; left: 50%; transform: translateX(-50%); width: max-content; max-width: min(92vw, 34rem); box-sizing: border-box;
		display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; padding: 12px 16px; background: var(--panel); color: var(--text);
		border: 2px solid var(--accent); border-radius: 10px; box-shadow: 0 6px 24px #0008; }
	.go { padding: 5px 12px; border-radius: 6px; background: var(--button); color: var(--button-text); font-weight: 600; text-decoration: none; }
</style>
