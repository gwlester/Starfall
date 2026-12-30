<script lang="ts">
	// Admin announcements (R28-2) and the admins' messages to this user: a strip at the top of every page until dismissed.
	import { onMount } from 'svelte';
	import { api, type Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { when } from '#lib/lobby.ts';

	let system = $state<Json[]>([]), mine = $state<Json[]>([]);
	onMount(async () => {
		try {
			const r = await api('/api/notices', undefined, { background: true });
			system = r.system || [];
			mine = (r.notices || []).filter((n: Json) => n.kind === 'admin_message');
		} catch { /* no banner when offline */ }
	});
	async function dismiss(id: number) {
		system = system.filter((n) => n.id !== id);
		await api('/api/notices/dismiss', { system_id: id });
		app.noticesRead++;
	}
	async function read(id: number) {
		mine = mine.filter((n) => n.id !== id);
		await api('/api/notices/dismiss', { id });
		app.noticesRead++;
	}
</script>

{#each mine as n (n.id)}
	<div class={['banner', 'mine', { warning: n.warning }]} role="region" aria-label="Message from the admins">
		<div class="text"><b>{n.warning ? '⚠ Warning from the Sun Barons admins' : '✉ From the Sun Barons admins'}</b> <span class="muted">{when(n.time)}</span>
			{#if n.about}<div class="muted">About your feedback: “{n.about}”</div>{/if}
			<div class="body">{n.text}</div></div>
		<button onclick={() => read(n.id)}>Got it</button>
	</div>
{/each}

{#each system as n (n.id)}
	<div class="banner" role="region" aria-label="Announcement">
		<span>📣 {n.text}</span>
		<button onclick={() => dismiss(n.id)}>Dismiss</button>
	</div>
{/each}

<style>
	.banner { display: flex; gap: 10px; align-items: center; padding: 6px 12px; border-bottom: 1px solid var(--border);
		background: color-mix(in srgb, var(--accent) 18%, var(--bg)); }
	.banner > span, .text { flex: 1; }
	.mine { background: var(--panel); border-left: 5px solid var(--accent); }
	.warning { border-left-color: var(--err); }
	.body { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
