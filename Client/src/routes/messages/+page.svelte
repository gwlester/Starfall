<script lang="ts">
	// What the admins wrote to this player, read or not, and the current announcements, dismissed or not.
	import { resolve } from '$app/paths';
	import { api, type Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import DateTimeField from '#lib/components/DateTimeField.svelte';
	import { when } from '#lib/lobby.ts';

	const TITLES: Record<string, string> = { message: '✉ Message', reply: '✉ Answer to your feedback', warning: '⚠ Warning', announcement: '📣 Announcement' };
	let L = $state<Json[] | null>(null), error = $state('');
	let show = $state<'all' | 'new' | 'read'>('all'), type = $state('all'), from = $state(''), to = $state('');      // dates: YYYY-MM-DD, whole days here
	const between = (t: number) => (!from || t * 1000 >= +new Date(from + 'T00:00:00')) && (!to || t * 1000 <= +new Date(to + 'T23:59:59.999'));
	const filtered = $derived(show !== 'all' || type !== 'all' || !!from || !!to);
	const shown = $derived((L || []).filter((m) => (show === 'all' || (show === 'read') === !!m.old) && (type === 'all' || m.kind === type) && between(m.time)));

	async function load() {
		try {
			const r = await api('/api/messages');
			if (r.error) return (error = r.error);
			L = [...(r.messages || []).map((m: Json) => ({ ...m, key: `m${m.id}`, old: m.read, state: m.read ? `read ${when(m.read)}` : 'new' })),
				...(r.announcements || []).map((n: Json) => ({ ...n, key: `a${n.id}`, kind: 'announcement', old: n.dismissed, state: (n.dismissed ? 'dismissed' : 'new') + (n.end ? `, shown until ${when(n.end)}` : '') }))]
				.sort((a, b) => b.time - a.time);
		} catch (e) {
			error = (e as Error).message;
		}
	}
	$effect(() => {
		void app.noticesRead;                          // also after "Got it" or "Dismiss" at the top of this page
		load();
	});
</script>

<svelte:head><title>Messages · Sun Barons</title></svelte:head>

<main>
	<h1 class="title">Messages</h1>
	<p class="muted">What the Sun Barons admins wrote to you, and the current announcements, also after you pressed <i>Got it</i> or <i>Dismiss</i>. To write to the admins, use Feedback.</p>
	{#if error}<p class="err" role="alert">{error}</p>
	{:else if !L}<p class="muted">Loading…</p>
	{:else}
		<div class="row">
			<label>Type <select aria-label="type" bind:value={type}><option value="all">all</option><option value="message">messages</option><option value="reply">answers to feedback</option><option value="warning">warnings</option><option value="announcement">announcements</option></select></label>
			<label>Show <select aria-label="show" bind:value={show}><option value="all">all</option><option value="new">new</option><option value="read">read or dismissed</option></select></label>
			<DateTimeField dateOnly label="From date" bind:value={from} />
			<DateTimeField dateOnly label="To date" bind:value={to} />
			{#if filtered}<button onclick={() => { show = type = 'all'; from = to = ''; }}>Clear filters</button>
				<span class="muted" role="status">{shown.length} of {L.length}</span>{/if}
		</div>
		<div class="cards">
			{#each shown as m (m.key)}
				<div class={['card', 'msg', { warning: m.kind === 'warning' }]} data-kind={m.kind}>
					<b>{TITLES[m.kind] || TITLES.message}</b> <span class="muted">{when(m.time)} · {m.state}</span>
					{#if m.about}<div class="muted">About your feedback: “{m.about}”</div>{/if}
					<div class="text">{m.text}</div>
				</div>
			{:else}<p class="muted">{L.length ? 'None match.' : 'None yet.'}</p>{/each}
		</div>
	{/if}
	<p><a href={resolve('/')}>← Games</a></p>
</main>

<style>
	.text { white-space: pre-wrap; overflow-wrap: anywhere; margin-top: 4px; }
	.warning { border-left: 5px solid var(--err); }
	label { display: inline-flex; gap: 6px; align-items: center; }
</style>
