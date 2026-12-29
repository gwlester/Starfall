<script lang="ts">
	// The lobby: announcements, your games, games you can join, and (with the view role) the others.
	import { onMount, untrack } from 'svelte';
	import { resolve } from '$app/paths';
	import { goto } from '$app/navigation';
	import { app } from '#lib/app.svelte.ts';
	import { api, errorText, type Json } from '#lib/api.ts';
	import { gameState, seatLabel, timeLeft, timeLimit, when } from '#lib/lobby.ts';
	import { clock, tick } from '#lib/clock.svelte.ts';
	import GameSettings from '#lib/components/GameSettings.svelte';
	import GameFilters from '#lib/components/GameFilters.svelte';
	import { applyFilter, filtering, keptFilter, type GameFilter } from '#lib/gamefilter.ts';
	import { soloGameBody } from '#lib/quick.ts';
	import SignIn from '#lib/components/SignIn.svelte';

	let L = $state<Json | null>(null), lessons = $state<Json[]>([]), notices = $state<Json[]>([]), error = $state('');

	async function load() {
		try {
			const [g, n, t] = await Promise.all([api('/api/games'), api('/api/notices'), api('/api/tutorials')]);
			L = g;
			lessons = t.lessons || [];
			notices = (n.notices || []).filter((x: Json) => x.kind !== 'admin_message');      // those are in the Banner
		} catch (e) {
			error = (e as Error).message;
		}
	}
	onMount(() => {
		tick();
		load();
	});
	$effect(() => { void app.dev; void app.waitChanged; load(); });
	let lastLoad = 0;
	$effect(() => {        // a turn's time ran out: the server plays it within a few seconds; then show the new turn
		const now = clock.now;
		const over = L && [...L.mine, ...L.open, ...(L.others || [])].some((g: Json) => g.status === 'running' && g.deadline && g.deadline < now - 6);
		if (over && now - lastLoad > 15) (lastLoad = now), load();
	});      // another test user picked: reload

	async function tutorial(lesson: string, restart: boolean) {
		if (restart && !confirm('Start this lesson again from the beginning?')) return;
		const r = await api('/api/tutorial', { lesson, restart });
		if (r.ok) await goto(resolve('/play/[id]', { id: r.id }));
		else error = (r.errors || [r.error]).join('; ');
	}
	// A quick solo game: the player and some AIs, made, started and opened in one go.
	let soloAis = $state(3), soloBusy = $state(false);
	// AWS without a subscription (ToDo 7): one new game a week, at most 3 AIs.
	const nextFree = $derived(app.limited && app.plan?.next_free_game > clock.now ? app.plan.next_free_game : null);
	let templates = $state<string[] | null>(null);                       // the settings this creator keeps (null: not known)
	$effect(() => {
		void app.dev;
		if (app.can('creator')) api('/api/me/templates').then((r) => (templates = r.templates?.map((t: Json) => t.name) ?? null), () => {});
	});
	const maxAis = $derived(app.limited ? app.plan?.free_ai_seats || 3 : 7);
	$effect(() => { if (soloAis > maxAis) soloAis = maxAis; });
	async function quickSolo() {
		soloBusy = true;
		error = '';
		try {
			const o = await api('/api/options');
			const made = await api('/api/games', soloGameBody(soloAis, o.star_odds));
			if (!made.ok) throw new Error(errorText(made));
			const started = await api(`/api/games/${made.id}/start`, {});
			if (!started.ok) throw new Error(errorText(started));
			if (app.aws) await app.load(); // the weekly count moved on
			await goto(resolve('/play/[id]', { id: made.id }));
		} catch (e) {
			error = `Quick solo game: ${(e as Error).message}`;
		}
		soloBusy = false;
	}
	async function dismiss(id: number) {
		await api('/api/notices/dismiss', { id });
		notices = notices.filter((n) => n.id !== id);
	}
	// Every box starts closed (but a guest's lessons: they are all a guest has); the ones this player opened stay open, kept in this browser.
	const OPEN_KEY = 'starfall.lobby.open';
	function readOpen(): string[] {
		try { return JSON.parse(localStorage.getItem(OPEN_KEY) || '[]'); } catch { return []; }
	}
	let opened = $state<string[]>(readOpen());
	function toggle(key: string) {
		opened = opened.includes(key) ? opened.filter((k) => k !== key) : [...opened, key];
		try { localStorage.setItem(OPEN_KEY, JSON.stringify(opened)); } catch { /* storage blocked: this visit only */ }
	}
	// Each list's filters and order stay as this player left them, kept in this browser for each player who signs in with it.
	const LISTS = ['mine', 'open', 'needsub', 'others'];
	function readFilters(who: string | undefined): Record<string, GameFilter> {
		let kept: Json = {};
		try { kept = (who && JSON.parse(localStorage.getItem(`starfall.lobby.filters.${who}`) || '{}')) || {}; } catch { /* storage blocked, or not ours: none set */ }
		return Object.fromEntries(LISTS.map((k) => [k, keptFilter(kept[k])]));
	}
	const player = $derived(app.me?.name as string | undefined);
	let whose = untrack(() => player);
	let filters = $state(readFilters(whose));
	$effect.pre(() => { if (player !== whose) filters = readFilters((whose = player)); });       // another player: theirs
	$effect(() => {
		const now = JSON.stringify(filters);
		if (whose) try { localStorage.setItem(`starfall.lobby.filters.${whose}`, now); } catch { /* storage blocked: this visit only */ }
	});

	const myMoves = $derived(((L?.mine || []) as Json[]).filter((g) => g.status === 'running' && g.my_move).length);
	const locked = (g: Json) => app.limited && !!g.needs_subscription;      // AWS: real-time games
	const sections = $derived((L ? [
		...(app.limited ? [{ key: 'needsub', title: 'Games you need a subscription to join', all: (L.open as Json[]).filter(locked), empty: 'None right now.' }] : []),
		{ key: 'mine', title: 'Your games', all: L.mine as Json[], empty: 'None yet.' },
		{ key: 'open', title: 'Open games you can join', all: (L.open as Json[]).filter((g) => !locked(g)), empty: 'None right now.' },
		...(app.can('view') || app.can('admin') ? [{ key: 'others', title: 'Other games', all: L.others as Json[], empty: 'None.' }] : [])
	] : []).map((s) => {
		const f = filters[s.key];
		const list = f ? applyFilter(s.all, f) : s.all;
		return { ...s, list, open: opened.includes(s.key), filtered: !!f && filtering(f),
			count: f && filtering(f) ? `${list.length} of ${s.all.length}` : String(s.all.length) };
	}));
</script>

<main>
	{#if error}<p class="err">{error}</p>{/if}
	{#if notices.length}
		<h2>Announcements ({notices.length})</h2>
		{#each notices as n (n.id)}
			<div class="card notice">
				<span class="grow"><span class="muted">{when(n.time)}</span> {n.text}</span>
				{#if n.game && n.kind === 'description'}<a href={resolve('/games/[id]', { id: n.game })}>Details</a>
				{:else if n.game}<a href={resolve('/play/[id]', { id: n.game })}>Open game</a>{/if}
				<button onclick={() => dismiss(n.id)}>Dismiss</button>
			</div>
		{/each}
	{/if}
	{#if lessons.length}
		<details class="card learn" open={app.guest || opened.includes('learn')}
			ontoggle={(e) => { if (!app.guest && (e.currentTarget as HTMLDetailsElement).open !== opened.includes('learn')) toggle('learn'); }}>
			<summary><b>Learn to play</b> <span class="muted">short practice games that show you how, step by step</span></summary>
			{#each lessons as x, i (x.id)}
				<div class="lesson" data-lesson={x.id}>
					<span class="grow"><b>{i + 1}. {x.name}</b>{#if x.done} <span class="ok">✓ done</span>{/if}<br /><span class="muted">{x.blurb}</span></span>
					{#if x.game}
						<button class={{ primary: !x.done }} onclick={() => tutorial(x.id, false)}>{x.done ? 'Open' : 'Continue'}</button>
						<button onclick={() => tutorial(x.id, true)}>Start again</button>
					{:else}
						<button class={{ primary: i === 0 || lessons[i - 1].done }} onclick={() => tutorial(x.id, false)}>Start</button>
					{/if}
				</div>
			{/each}
		</details>
	{/if}
	{#if app.guest}
		<SignIn />
	{:else}
	<div class="row">
		{#if app.can('creator')}
			{#if nextFree}<button class="primary" disabled>Create a game</button>
			{:else}<a class="button primary" href={resolve('/create')}>Create a game</a>
				{#if templates?.length}<select aria-label="Create a game from a template" onchange={(e) => goto(`${resolve('/create')}?template=${encodeURIComponent(e.currentTarget.value)}`)}>
					<option value="" selected disabled>From a template…</option>{#each templates as t (t)}<option value={t}>{t}</option>{/each}</select>
				{:else if templates}<a class="button" href={resolve('/create')} title="You have none yet: the create page says how to save one">From a template</a>{/if}{/if}
			{#if templates?.length}<a class="button" href={resolve('/templates')}>Manage templates</a>{/if}
			<span class="solo" title="you against AIs of random levels, races at random, on a map made for the game, standard rules, no time limit">
				<button onclick={quickSolo} disabled={soloBusy || !!nextFree}>{soloBusy ? 'Making your game…' : 'Quick solo game'}</button>
				<label>against <select aria-label="AIs in a quick solo game" bind:value={soloAis}>{#each [1, 2, 3, 4, 5, 6, 7].filter((k) => k <= maxAis) as k (k)}<option value={k}>{k}</option>{/each}</select> AI{soloAis > 1 ? 's' : ''}</label>
			</span>
			{#if nextFree}<span class="muted" data-testid="next-free">Your next free game: {when(nextFree)} · <a href={resolve('/subscribe')}>subscriptions</a></span>
			{:else if app.limited}<span class="muted">Free account: one new game a week, up to {maxAis} AIs · <a href={resolve('/subscribe')}>subscriptions</a>{app.soon}</span>{/if}
		{:else}
			<span class="muted">Ask an admin for the creator role to create games.</span>
		{/if}
	</div>
	{#if !L && !error}<p class="muted">Loading games…</p>{/if}
	{#each sections as s (s.key)}
		<h2 class="sect"><button type="button" class="fold" aria-expanded={s.open} aria-controls={`games-${s.key}`} onclick={() => toggle(s.key)}><span class="tri" aria-hidden="true">{s.open ? '▾' : '▸'}</span> {s.title} ({s.count})</button>{#if s.key === 'mine' && myMoves}{' '}<span class="due moves" data-testid="my-moves">{myMoves} game{myMoves === 1 ? '' : 's'} waiting on your move</span>{/if}</h2>
		<div id={`games-${s.key}`} hidden={!s.open}>
		{#if s.key === 'needsub'}<p class="muted">Real-time games: everyone plays at once, with a few minutes for each turn. <a href={resolve('/subscribe')}>See subscriptions</a>{app.soon}</p>{/if}
		{#if filters[s.key] && (s.all.length > 1 || s.filtered)}<GameFilters bind:filter={filters[s.key]} list={s.all} label={s.title} kind={s.key as 'open' | 'needsub' | 'mine' | 'others'} />{/if}
		<div class="cards">
		{#each s.list as g (g.id)}
			<div class="card" data-game={g.name}>
				<b>{g.name}</b>
				<span class="muted">by {g.creator} · {gameState(g)}{g.visibility === 'invite' ? ' · invitation only' : ''}{g.tutorial ? '' : ` · ${timeLimit(g.settings || g)}`}</span>
				{#if g.status === 'running' && g.deadline}· <span class={["left", { due: g.deadline - clock.now < (g.deadline_minutes ? 30 : 3600) }]} title="time left in this turn">⏱ {timeLeft(g.deadline, !!g.deadline_minutes, clock.now)} left</span>{/if}
				{#if g.status === 'running' && g.me}
					· {#if g.my_move}<span class="due">your move</span>{:else}<span class="muted">waiting for others</span>{/if}
				{/if}
				{#if g.unread}· <span class="due" title="unread chat">💬 {g.unread} new</span>{/if}
				{#if g.about}<div class="muted" data-about dir="auto">{g.about}</div>{/if}
				<div>
					{#each g.seats as seat, i (i)}
						<span class="seat" style:border-color={seat.color || null}>{seatLabel(seat)}{seat.side ? ` · ${seat.side}` : ''}</span>
					{/each}
				</div>
				<div class="row">
					{#if g.status !== 'lobby' && g.me}<a href={resolve('/play/[id]', { id: g.id })}>Play</a>{/if}
					<a href={resolve('/games/[id]', { id: g.id })}>Details</a>
				</div>
				{#if g.settings}<details class="gs"><summary>Settings</summary><GameSettings settings={g.settings} map={g.map} gid={app.guest ? undefined : g.id} /></details>{/if}
			</div>
		{:else}
			<div class="muted">{s.all.length ? 'No games match these filters.' : s.empty}</div>
		{/each}
		</div>
		</div>
	{/each}
	{/if}
</main>

<style>
	.learn summary, .gs summary { cursor: pointer; }
	.sect { margin-bottom: 4px; }
	.moves { margin-left: 8px; font-weight: 600; letter-spacing: normal; text-transform: none; }
	.fold { all: unset; cursor: pointer; }
	.fold:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
	.tri { display: inline-block; width: 1em; }
	.left { font-variant-numeric: tabular-nums; }
	.lesson { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; padding: 6px 0; border-top: 1px solid var(--border); margin-top: 6px; }
	.notice { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
	.grow { flex: 1; }
	.solo { display: inline-flex; gap: 6px; align-items: center; flex-wrap: wrap; }
</style>
