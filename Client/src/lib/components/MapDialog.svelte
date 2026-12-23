<script lang="ts">
	// A game's star map to look at before joining (or later): stars, clouds and entry points. The home stars and the
	// guarded star are left out; the game shows those to its players when they may know.
	import { api, type Json } from '#lib/api.ts';
	import MapEditor from '#lib/maps/MapEditor.svelte';

	let { gid, map, onclose }: { gid: string; map: Json; onclose: () => void } = $props();
	let dlg: HTMLDialogElement | undefined = $state();
	let m = $state<Json | null>(null), err = $state('');
	$effect(() => dlg?.showModal());
	$effect(() => { load(gid, map.id); });
	async function load(id: string, mapId: string) {
		try {
			let r = await api(`/api/games/${id}/map`);                       // the game's own copy
			if (!r.map) {                                                    // a server without that call: built-in maps never change
				r = await api(`/api/maps/${encodeURIComponent(mapId)}`);
				if (!r.builtin) r = {};
			}
			if (r.map) m = { ...r.map, home_stars: [], guarded: null };
			else err = "This game's map cannot be shown.";
		} catch (e) {
			err = String((e as Error).message || e);
		}
	}
</script>

<dialog bind:this={dlg} {onclose} aria-labelledby="gmTitle">
	<h2 id="gmTitle">{map.name}</h2>
	{#if m}
		<p class="muted">{m.stars.length} stars · {m.entries.length} numbered entry points. Drag to move; use the wheel or + and − to zoom.</p>
		<MapEditor map={m} readonly plain />
	{:else if err}<p class="err" role="alert">{err}</p>
	{:else}<p class="muted">Loading…</p>{/if}
	<button class="primary" onclick={() => dlg?.close()}>Close</button>
</dialog>

<style>
	dialog { width: min(900px, 96vw); max-height: 94vh; box-sizing: border-box; background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }
	dialog::backdrop { background: rgb(0 0 0 / 0.6); }
	h2 { margin: 0 0 6px; }
	p { margin: 4px 0 8px; }
</style>
