<script lang="ts">
	// Star maps (ToDo 9): your own maps (generate, upload, paint clouds, mark entries, home stars and the guarded star;
	// offer one to everyone for an admin to approve) and the maps everyone can use.
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { api, errorText, type Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { when } from '#lib/lobby.ts';
	import MapEditor from '#lib/maps/MapEditor.svelte';
	import * as mapgen from '#lib/maps/mapgen.ts';

	let L = $state<Json | null>(null), msg = $state(''), bad = $state(false);
	let draft = $state<Json | null>(null), draftId = $state(''), draftMine = $state(false), check = $state<Json | null>(null);
	let genStars = $state(54), genPlayers = $state(4), genAuto = $state(true), genName = $state('');
	let fileInput = $state<HTMLInputElement | null>(null);
	const say = (t: string, b = false) => ((msg = t), (bad = b));

	async function load() {
		L = await api('/api/maps');
	}
	onMount(async () => {
		await load();
		const v = page.url.searchParams.get('view');
		if (v) await open(v);
	});

	const STATUS: Record<string, string> = { private: 'private (your invitation games only)', pending: 'waiting for an admin', public: 'public', rejected: 'not approved' };

	function edit(m: Json, id = '', mine = true) {
		draft = structuredClone(m);
		draftId = id;
		draftMine = mine;
		check = null;
		say('');
		setTimeout(() => document.getElementById('editor')?.scrollIntoView({ behavior: 'smooth' }), 0);
	}
	async function open(id: string, copy = false) {
		const r = await api(`/api/maps/${id}`);
		if (r.error) return say(r.error, true);
		const mine = r.owner === app.me?.name;
		if (copy) {
			edit({ ...r.map, id: '', name: `${r.map.name} (copy)`.slice(0, 40), author: '' }, '', true);
			await runCheck(); // a copy is checked as a new map
		} else {
			edit(r.map, mine ? id : '', mine);
			check = r.check;
		}
	}
	async function generate() {
		try {
			const m = mapgen.generate(+genStars, +genPlayers, undefined, { auto: genAuto, name: genName.trim().slice(0, 40), odds: L?.star_odds, author: app.me?.display || app.me?.name || '' });
			edit(m);
			await runCheck();
		} catch (e) {
			say((e as Error).message, true);
		}
	}
	async function upload(ev: Event) {
		const f = (ev.currentTarget as HTMLInputElement).files?.[0];
		if (!f) return;
		try {
			const m = JSON.parse(await f.text());
			edit({ format: 2, clouds: [], entries: [], home_stars: [], guarded: null, ...m, id: '' });
			await runCheck();
		} catch {
			say('That file is not JSON.', true);
		}
		if (fileInput) fileInput.value = '';
	}
	async function runCheck() {
		if (!draft) return;
		check = await api('/api/maps/check', { map: draft });
	}
	async function autopick(what: mapgen.Pick[]) {
		if (!draft) return;
		try {
			draft = mapgen.autopick(structuredClone($state.snapshot(draft)) as mapgen.StarMap, what);
		} catch (e) {
			return say((e as Error).message, true);
		}
		await runCheck();
	}
	async function save() {
		const r = await api('/api/maps', { id: draftId || null, map: draft });
		if (!r.ok) {
			check = { ok: false, errors: r.errors || [errorText(r)], warnings: r.warnings || [] };
			return say('Not saved: fix the errors first.', true);
		}
		draftId = r.id;
		say(r.was_public ? 'Saved. The map is private again: offer it to everyone once more for a new review.' : 'Saved.');
		check = { ok: true, errors: [], warnings: r.warnings };
		await load();
	}
	async function share(m: Json, pub: boolean) {
		const r = await api(`/api/maps/${m.id}/share`, { public: pub });
		say(r.ok ? (pub ? `'${m.name}' waits for an admin to approve it.` : `'${m.name}' is private again.`) : errorText(r), !r.ok);
		await load();
	}
	async function del(m: Json) {
		if (!confirm(`Delete the map '${m.name}'? Games already using it keep their own copy.`)) return;
		const r = await api(`/api/maps/${m.id}/delete`, {});
		say(r.ok ? 'Deleted.' : errorText(r), !r.ok);
		if (draftId === m.id) draft = null;
		await load();
	}
	function download(m: Json) {
		const a = document.createElement('a');
		a.href = URL.createObjectURL(new Blob([JSON.stringify(m, null, 1)], { type: 'application/json' }));
		a.download = `${(m.name || 'map').replace(/[^A-Za-z0-9_-]+/g, '-')}.json`;
		a.click();
		URL.revokeObjectURL(a.href);
	}
	async function downloadId(id: string) {
		const r = await api(`/api/maps/${id}`);
		if (r.map) download(r.map);
	}
</script>

<main>
	<p><a href={resolve('/')}>← Games</a></p>
	<h1 class="title">Star maps</h1>
	{#if app.limited}<p class="muted" data-testid="free-limits">Making, saving and sharing star maps needs a <a href={resolve('/subscribe')}>subscription</a>{app.soon}.
		You can look at them, try them out, and use any public one in your games.</p>{/if}
	{#if msg}<p class={bad ? 'err' : 'ok'} role="status">{msg}</p>{/if}
	{#if !L}
		<p class="muted">Loading…</p>
	{:else}
		{#if draft}
			<section id="editor" class="card" aria-label="Map">
				{#if draftMine}
					<div class="row">
						<label>Name <input maxlength="40" bind:value={draft.name} /></label>
						<label class="grow">Description <input maxlength="500" bind:value={draft.description} style="width:100%" /></label>
					</div>
				{:else}<h3>{draft.name}</h3><p class="muted">{draft.description}</p>{/if}
				<p class="muted">{draft.stars.length} stars · {draft.clouds.length} cloud discs · {draft.entries.length} entry points (up to {draft.entries.length} players){draft.guarded ? ` · guarded star ${draft.guarded}` : ''}</p>
				<MapEditor bind:map={draft} readonly={!draftMine} />
				{#if draftMine}
					<div class="row">
						<span class="muted">Let the generator pick:</span>
						<button onclick={() => autopick(['entries', 'homes', 'guarded'])}>entry points, home stars and guarded star</button>
						<button onclick={() => autopick(['homes'])}>home stars</button>
						<button onclick={() => autopick(['guarded'])}>guarded star</button>
						<button onclick={() => autopick(['clouds'])}>clouds</button>
					</div>
					<div class="row">
						<button onclick={runCheck}>Check</button>
						<button class="primary" onclick={save}>Save</button>
						<button onclick={() => download(draft)}>Download</button>
						<button onclick={() => (draft = null)}>Close</button>
					</div>
				{:else}<div class="row"><button onclick={() => (draft = null)}>Close</button></div>{/if}
				{#if check}
					<div data-testid="map-check">
						{#if check.ok}<p class="ok">All checks pass.</p>{/if}
						{#each check.errors || [] as e (e)}<p class="err">✗ {e}</p>{/each}
						{#each check.warnings || [] as w (w)}<p class="muted">⚠ {w}</p>{/each}
					</div>
				{/if}
			</section>
		{/if}
		{#if L.can_make}
			<h3>Your maps</h3>
			{#if !L.mine.length}<p class="muted">None yet: generate one or upload a file below.</p>{/if}
			<div class="cards wide">
			{#each L.mine as m (m.id)}
				<div class="card row" data-map={m.id}>
					<span class="grow"><b>{m.name}</b> <span class="muted">· {m.stars} stars · up to {m.max_players} players · {STATUS[m.status]}{m.note ? `: ${m.note}` : ''} · changed {when(m.updated)}</span></span>
					<button onclick={() => open(m.id)}>Edit</button>
					{#if m.status === 'private' || m.status === 'rejected'}<button onclick={() => share(m, true)}>Offer to everyone</button>
					{:else}<button onclick={() => share(m, false)}>Make private</button>{/if}
					<button onclick={() => downloadId(m.id)}>Download</button>
					<button onclick={() => del(m)}>Delete</button>
				</div>
			{/each}
			</div>

			<h3>New map</h3>
			<div class="card">
				<div class="row">
					<label>Name <input maxlength="40" bind:value={genName} placeholder="Random map" /></label>
					<label>Stars <input type="number" min={mapgen.MIN_STARS} max={mapgen.MAX_STARS} bind:value={genStars} style="width:5.5em" /></label>
					<label>Players <select aria-label="Players" bind:value={genPlayers}>{#each Array.from({ length: 11 }, (_, i) => i + 2) as k (k)}<option value={k}>{k}</option>{/each}</select></label>
					<label><input type="checkbox" bind:checked={genAuto} /> let the generator pick entry points, home stars, the guarded star and clouds</label>
					<button class="primary" onclick={generate}>Generate</button>
				</div>
				<p class="muted">Stars are scattered at the real density near the Sun, seen from above, and spaced like The Frontier (2.4 units to the nearest neighbour on average), so ship speeds and ranges feel the same. Entry points go evenly along the edge.</p>
				<div class="row"><label>Or upload a map file (JSON) <input type="file" accept=".json,application/json" bind:this={fileInput} onchange={upload} /></label>
					<a href={resolve('/help') + '#help-map-format'}>the file format</a></div>
			</div>
		{:else}
			<p class="muted">Making maps needs the creator role.</p>
		{/if}

		<h3>Maps everyone can use</h3>
		<div class="cards wide">
		{#each L.public as m (m.id)}
			<div class="card row" data-map={m.id}>
				<span class="grow"><b>{m.name}</b> <span class="muted">· {m.author_display || 'Sun Barons'} · {m.stars} stars · up to {m.max_players} players</span></span>
				<button onclick={() => open(m.id)}>View</button>
				<button onclick={() => downloadId(m.id)}>Download</button>
				{#if L.can_make}<button onclick={() => open(m.id, true)}>Copy to my maps</button>{/if}
			</div>
		{/each}
		</div>

	{/if}
</main>

<style>
	.row { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; margin: 6px 0; }
	.grow { flex: 1 1 260px; }
	label { display: inline-flex; gap: 6px; align-items: center; }
	.ok { color: var(--ok); }
	p.err { margin: 2px 0; }
</style>
