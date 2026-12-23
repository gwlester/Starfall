<script lang="ts">
	// A game's settings as a list; rule and way-to-win names come from /api/options (fetched once).
	import { api, type Json } from '#lib/api.ts';
	import { settingsList, type Names } from '#lib/lobby.ts';
	import { onMount } from 'svelte';

	let { settings, map = undefined }: { settings: Json; map?: Json } = $props();
	let names = $state<Names>({});
	onMount(async () => {
		names = await loadNames();
	});
	const rows = $derived(settingsList(settings, map, names));
</script>

<script lang="ts" module>
	let cached: Promise<Names> | null = null;
	function loadNames(): Promise<Names> {
		cached ??= api('/api/options').then((o: Json) => {
			const out: Names = {};
			for (const r of o.optional_rules || []) out[r.id] = r.name;
			for (const w of o.win_conditions || []) out[w.id] = w.name;
			return out;
		}).catch(() => ((cached = null), {}));
		return cached;
	}
</script>

<dl class="settings" data-testid="game-settings">
	{#each rows as [k, v] (k)}<dt>{k}</dt><dd>{v}</dd>{/each}
</dl>

<style>
	.settings { display: grid; grid-template-columns: max-content 1fr; gap: 3px 12px; margin: 6px 0; }
	dt { color: var(--muted); }
	dd { margin: 0; }
	@media (max-width: 520px) { .settings { grid-template-columns: 1fr; } dd { margin-bottom: 4px; } }
</style>
