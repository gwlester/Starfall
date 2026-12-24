<script lang="ts">
	// A game's settings as a list; rule and way-to-win names come from /api/options (fetched once).
	import { api, type Json } from '#lib/api.ts';
	import { settingsList, type Names } from '#lib/lobby.ts';
	import { onMount } from 'svelte';
	import MapDialog from './MapDialog.svelte';

	// gid: the game, to offer "Show the map" (left out inside the game, where the map is on the screen)
	let { settings, map = undefined, gid = undefined }: { settings: Json; map?: Json; gid?: string } = $props();
	let showMap = $state(false);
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

{#if map && gid}
	<button class="show" onclick={() => (showMap = true)}>
		<svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><path d="M4 16 L9 6 L14 12 L18 4" fill="none" stroke="currentColor" stroke-dasharray="2 2" />
			<circle cx="4" cy="16" r="2.4" fill="currentColor" /><circle cx="9" cy="6" r="2" fill="currentColor" /><circle cx="14" cy="12" r="2.6" fill="currentColor" /><circle cx="18" cy="4" r="1.8" fill="currentColor" /></svg>
		Show the map</button>
{/if}
<div class="fit">
<dl class="settings" data-testid="game-settings">
	{#each rows as [k, v] (k)}<dt>{k}</dt><dd>{v}</dd>{/each}
</dl>
</div>
{#if showMap && gid}<MapDialog {gid} {map} onclose={() => (showMap = false)} />{/if}

<style>
	.settings { display: grid; grid-template-columns: max-content 1fr; gap: 3px 12px; margin: 6px 0; }
	.fit { container-type: inline-size; }
	@container (min-width: 900px) { .settings { grid-template-columns: repeat(2, max-content 1fr); } }       /* two settings side by side where there is room */
	dt { color: var(--muted); }
	dd { margin: 0; }
	.show { display: flex; gap: 8px; align-items: center; margin: 10px 0; padding: 8px 16px; font-weight: 600; color: var(--accent); background: none; border: 2px solid var(--accent); }
	@media (max-width: 520px) { .settings { grid-template-columns: 1fr; } dd { margin-bottom: 4px; } }
</style>
