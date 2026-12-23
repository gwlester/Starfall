<script lang="ts">
	// Admin announcements (R28-2): a strip at the top of every page until dismissed.
	import { onMount } from 'svelte';
	import { api, type Json } from '#lib/api.ts';

	let system = $state<Json[]>([]);
	onMount(async () => {
		try {
			system = (await api('/api/notices', undefined, { background: true })).system || [];
		} catch { /* no banner when offline */ }
	});
	async function dismiss(id: number) {
		system = system.filter((n) => n.id !== id);
		await api('/api/notices/dismiss', { system_id: id });
	}
</script>

{#each system as n (n.id)}
	<div class="banner" role="region" aria-label="Announcement">
		<span>📣 {n.text}</span>
		<button onclick={() => dismiss(n.id)}>Dismiss</button>
	</div>
{/each}

<style>
	.banner { display: flex; gap: 10px; align-items: center; padding: 6px 12px; border-bottom: 1px solid var(--border);
		background: color-mix(in srgb, var(--accent) 18%, var(--bg)); }
	.banner span { flex: 1; }
</style>
