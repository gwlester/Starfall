<script lang="ts">
	// Creators' themes (ToDo 11): their own look for their games. Start from a built-in set, change colors, font and
	// styles, upload SVG pictures for any of the fixed list; the server cleans every picture (the preview shows the
	// cleaned copy). Private themes work in your invitation games; offer one to everyone for an admin to approve.
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { api, errorText, type Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { ART_SETS } from '#lib/art/sets.js';
	import { BASE_PLAYER, section } from '#lib/art/samples.js';
	import { themeArt } from '#lib/art/theme.ts';

	let L = $state<Json | null>(null), msg = $state(''), bad = $state(false);
	let draft = $state<Json | null>(null), draftId = $state(''), draftMine = $state(false), check = $state<Json | null>(null);
	let fileInput = $state<HTMLInputElement | null>(null);
	const say = (t: string, b = false) => ((msg = t), (bad = b));

	const UI: [string, string][] = [['bg', 'background'], ['panel', 'panels'], ['border', 'borders'], ['text', 'text'], ['muted', 'quiet text'], ['accent', 'accent'],
		['ok', 'good news'], ['err', 'bad news'], ['button', 'buttons'], ['buttonText', 'button text']];
	const STARS: [string, string][] = [['blue', 'B stars'], ['green', 'F stars'], ['yellow', 'G stars'], ['orange', 'K stars'], ['red', 'M stars']];
	const PLAYERS: [string, string][] = [['beavers', 'Beavers'], ['bwbach', 'Bwbach'], ['alp', 'Alp'], ['badgers', 'Badgers'], ['human', 'Humans']];
	const PIC_NAMES: Record<string, string> = {
		background: 'map background (fills the map)', star: 'star (drawn in each star type’s color)', colony: 'colony marker', fleet: 'fleet marker (ship count on top)', entry: 'entry point'
	};
	const picName = (k: string) => PIC_NAMES[k] || k.replace('_', ': ').replace('_', ' ');

	async function load() {
		L = await api('/api/themes');
	}
	onMount(async () => {
		await load();
		const v = page.url.searchParams.get('view');
		if (v) await open(v);
	});

	const STATUS: Record<string, string> = { private: 'private (your invitation games only)', pending: 'waiting for an admin', public: 'public', rejected: 'not approved' };
	const base = $derived.by(() => { const b = (ART_SETS.find((a) => a.id === draft?.base) || ART_SETS[0]) as Json; return { ...b, players: b.players || BASE_PLAYER }; });
	const preview = $derived(check?.theme ? themeArt({ ...check.theme, id: draftId || 'draft' }) : null);
	const previewHtml = $derived(preview ? section(preview) : '');

	function edit(t: Json, id = '', mine = true) {
		draft = { ui: {}, starColors: {}, players: {}, cloud: {}, route: {}, range: {}, pictures: {}, ...structuredClone(t) };
		draftId = id;
		draftMine = mine;
		say('');
		recheck();
		setTimeout(() => document.getElementById('editor')?.scrollIntoView({ behavior: 'smooth' }), 0);
	}
	function newTheme() {
		edit({ format: 1, name: 'My theme', description: '', base: 'minimal', font: null });
	}
	async function open(id: string, copy = false) {
		const r = await api(`/api/themes/${id}`);
		if (r.error) return say(r.error, true);
		if (copy) edit({ ...r.theme, id: '', name: `${r.theme.name} (copy)`.slice(0, 40), author: '' });
		else edit(r.theme, r.owner === app.me?.name ? id : '', r.owner === app.me?.name);
	}
	let timer: ReturnType<typeof setTimeout> | undefined;
	function recheck() {
		clearTimeout(timer);
		timer = setTimeout(async () => {
			if (draft && app.can('creator')) check = await api('/api/themes/check', { theme: $state.snapshot(draft) });
			else if (draft && !draftMine) check = { ok: true, errors: [], warnings: [], theme: $state.snapshot(draft) }; // viewing a saved theme: already clean
		}, 250);
	}
	function setColor(group: string, k: string, v: string | null) {
		if (!draft) return;
		if (v === null) delete draft[group][k];
		else draft[group][k] = v;
		recheck();
	}
	async function pictureFile(k: string, ev: Event) {
		const input = ev.currentTarget as HTMLInputElement, f = input.files?.[0];        // the event forgets it while the file is read
		if (!f || !draft) return;
		draft.pictures[k] = await f.text();
		input.value = '';
		recheck();
	}
	function dropPicture(k: string) {
		if (!draft) return;
		delete draft.pictures[k];
		recheck();
	}
	async function uploadJson(ev: Event) {
		const f = (ev.currentTarget as HTMLInputElement).files?.[0];
		if (!f) return;
		try {
			edit({ ...JSON.parse(await f.text()), id: '' });
		} catch {
			say('That file is not JSON.', true);
		}
		if (fileInput) fileInput.value = '';
	}
	async function save() {
		const r = await api('/api/themes', { id: draftId || null, theme: $state.snapshot(draft) });
		if (!r.ok) {
			check = { ...(check || {}), ok: false, errors: r.errors || [errorText(r)], warnings: r.warnings || [] };
			return say('Not saved: fix the errors first.', true);
		}
		draftId = r.id;
		draft = { ...draft, ...r.theme };
		say(r.was_public ? 'Saved. The theme is private again: offer it to everyone once more for a new review.' : 'Saved.');
		await load();
	}
	async function share(t: Json, pub: boolean) {
		const r = await api(`/api/themes/${t.id}/share`, { public: pub });
		say(r.ok ? (pub ? `'${t.name}' waits for an admin to approve it.` : `'${t.name}' is private again.`) : errorText(r), !r.ok);
		await load();
	}
	async function del(t: Json) {
		if (!confirm(`Delete the theme '${t.name}'? Games already using it keep their own copy.`)) return;
		const r = await api(`/api/themes/${t.id}/delete`, {});
		say(r.ok ? 'Deleted.' : errorText(r), !r.ok);
		if (draftId === t.id) draft = null;
		await load();
	}
	function download(t: Json) {
		const a = document.createElement('a');
		a.href = URL.createObjectURL(new Blob([JSON.stringify(t, null, 1)], { type: 'application/json' }));
		a.download = `${(t.name || 'theme').replace(/[^A-Za-z0-9_-]+/g, '-')}.theme.json`;
		a.click();
		URL.revokeObjectURL(a.href);
	}
	const hex6 = (v: string) => (/^#[0-9a-fA-F]{6}$/.test(v) ? v : /^#[0-9a-fA-F]{3}$/.test(v) ? '#' + [...v.slice(1)].map((c) => c + c).join('') : v.slice(0, 7));
</script>

<main>
	<p><a href={resolve('/')}>← Games</a></p>
	<h1 class="title">Themes</h1>
	{#if app.limited}<p class="muted" data-testid="free-limits">Making, saving and sharing themes needs a <a href={resolve('/subscribe')}>subscription</a>{app.soon}.
		You can look at them, try them out, and use any public one in your games.</p>{/if}
	{#if msg}<p class={bad ? 'err' : 'ok'} role="status">{msg}</p>{/if}
	{#if !L}
		<p class="muted">Loading…</p>
	{:else}
		{#if draft}
			<section id="editor" class="card" aria-label="Theme">
				{#if draftMine}
					<div class="row">
						<label>Name <input maxlength="40" bind:value={draft.name} oninput={recheck} /></label>
						<label class="grow">Description <input maxlength="300" bind:value={draft.description} oninput={recheck} style="width:100%" /></label>
					</div>
					<div class="row">
						<label>Start from <select bind:value={draft.base} onchange={recheck}>{#each ART_SETS as a (a.id)}<option value={a.id}>{a.name}</option>{/each}</select></label>
						<label>Font <select bind:value={draft.font} onchange={recheck}><option value={null}>as the set</option>{#each L.fonts as f (f)}<option value={f}>{f}</option>{/each}</select></label>
						<label><input type="checkbox" bind:checked={draft.light} onchange={recheck} /> light colors (pale background)</label>
					</div>
					{#each [['ui', 'Colors', UI], ['starColors', 'Star types', STARS], ['players', 'Players', PLAYERS]] as [group, title, keys] (group)}
						<h3>{title}</h3>
						<div class="colors">
							{#each keys as [k, label] (k)}
								<span class="col">
									<input type="color" aria-label="{title}: {label}" value={hex6(draft[group as string][k] || (base[group as string] || {})[k] || '#888888')}
										oninput={(e) => setColor(group as string, k, e.currentTarget.value)} />
									<span class={{ muted: !draft[group as string][k] }}>{label}</span>
									{#if draft[group as string][k]}<button class="link" title="Back to the set's color" onclick={() => setColor(group as string, k, null)}>×</button>{/if}
								</span>
							{/each}
						</div>
					{/each}
					<h3>Clouds, routes and range circles</h3>
					<div class="row">
						<label>Clouds <input type="color" aria-label="Cloud color" value={hex6(draft.cloud.fill || '#888888')} oninput={(e) => setColor('cloud', 'fill', e.currentTarget.value)} /></label>
						<label>see-through <input type="range" min="0" max="1" step="0.05" value={draft.cloud.fill_opacity ?? 0.2} oninput={(e) => { draft!.cloud.fill_opacity = +e.currentTarget.value; recheck(); }} /></label>
						<label>Routes <input type="color" aria-label="Route color" value={hex6(draft.route.color || '#888888')} oninput={(e) => setColor('route', 'color', e.currentTarget.value)} /></label>
						<label>Range <input type="color" aria-label="Range color" value={hex6(draft.range.color || '#888888')} oninput={(e) => setColor('range', 'color', e.currentTarget.value)} /></label>
						<button onclick={() => { draft!.cloud = {}; draft!.route = {}; draft!.range = {}; recheck(); }}>as the set</button>
					</div>
					<h3>Pictures <span class="muted small">(SVG files; anything not uploaded comes from the set; <a href={resolve('/help') + '#help-theme-pictures'}>how to draw them</a>)</span></h3>
					<div class="pics">
						{#each L.pictures as k (k)}
							<div class="pic" data-pic={k}>
								<span class="name">{picName(k)}</span>
								{#if draft.pictures[k]}<span class="ok small">uploaded</span> <button class="link" onclick={() => dropPicture(k)}>remove</button>
								{:else}<span class="muted small">from the set</span>{/if}
								<label class="up">upload <input type="file" accept=".svg,image/svg+xml" aria-label="Picture: {picName(k)}" onchange={(e) => pictureFile(k, e)} /></label>
							</div>
						{/each}
					</div>
				{:else}<h3>{draft.name}</h3><p class="muted">{draft.description}</p>{/if}
				{#if check}
					<div data-testid="theme-check">
						{#each check.errors || [] as e, i (i)}<p class="err">✗ {e}</p>{/each}
						{#each check.warnings || [] as w, i (i)}<p class="warn">⚠ {w}</p>{/each}
						{#if check.ok && !check.warnings?.length}<p class="ok">✓ The theme passes the checks.</p>{/if}
					</div>
				{/if}
				<div class="row">
					{#if draftMine}<button class="primary" onclick={save}>Save</button>{/if}
					<button onclick={() => download(check?.theme || $state.snapshot(draft))}>Download</button>
					{#if draftId}<a href={resolve('/art') + '?set=theme:' + draftId} target="_blank">samples page</a>{/if}
					<button onclick={() => (draft = null)}>Close</button>
				</div>
				<h3>Preview</h3>
				<div class="preview" data-testid="theme-preview">{@html previewHtml}</div>
			</section>
		{/if}

		<h3>Your themes</h3>
		<div class="cards wide">
		{#each L.mine as t (t.id)}
			<div class="card line" data-theme={t.name}>
				<span class="grow"><b>{t.name}</b> <span class="muted">· {STATUS[t.status]}{t.note ? ` (${t.note})` : ''} · from {ART_SETS.find((a) => a.id === t.base)?.name} · {t.pictures} pictures</span></span>
				<button onclick={() => open(t.id)}>Edit</button>
				{#if t.status === 'private' || t.status === 'rejected'}<button onclick={() => share(t, true)}>Offer to everyone</button>
				{:else}<button onclick={() => share(t, false)}>Make private</button>{/if}
				<button onclick={() => del(t)}>Delete</button>
			</div>
		{:else}<p class="muted">None yet{L.can_make ? ': make one below.' : '.'}</p>{/each}
		</div>

		{#if L.can_make}
			<h3>New theme</h3>
			<div class="card row">
				<button class="primary" onclick={newTheme}>New theme</button>
				<label>or upload a theme file <input bind:this={fileInput} type="file" accept=".json,application/json" onchange={uploadJson} /></label>
				<span class="muted">A theme is only data: colors, a font from a list, and SVG pictures, which the server cleans (no scripts, links or outside files).</span>
			</div>
		{:else}<p class="muted">Ask an admin for the creator role to make themes.</p>{/if}

		<h3>Themes everyone can use</h3>
		<p class="muted">Besides the four built-in looks (<a href={resolve('/art')} target="_blank">samples</a>):</p>
		<div class="cards wide">
		{#each L.public as t (t.id)}
			<div class="card line" data-theme={t.name}>
				<span class="grow"><b>{t.name}</b> <span class="muted">· {t.author_display}</span></span>
				<button onclick={() => open(t.id)}>View</button>
				{#if L.can_make}<button onclick={() => open(t.id, true)}>Copy to my themes</button>{/if}
			</div>
		{:else}<p class="muted">None yet.</p>{/each}
		</div>
	{/if}
</main>

<style>
	.row { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: center; margin: 6px 0; }
	.line { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
	.grow { flex: 1; min-width: 0; }
	label { display: inline-flex; gap: 6px; align-items: center; }
	.colors { display: flex; flex-wrap: wrap; gap: 6px 14px; }
	.col { display: inline-flex; gap: 4px; align-items: center; }
	input[type='color'] { width: 2.2em; height: 1.8em; padding: 0; border: 1px solid var(--border); background: none; }
	.pics { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 6px; }
	.pic { display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; border: 1px solid var(--border); border-radius: 6px; padding: 6px; }
	.pic .name { flex: 1 1 100%; }
	.up input { max-width: 12em; }
	.small { font-size: 0.85em; }
	.warn { color: var(--accent); }
	.preview { overflow-x: auto; border-radius: 6px; }
	.preview :global(.set) { padding: 12px; }
	.preview :global(.grid) { display: grid; grid-template-columns: minmax(0, 640px) 1fr; gap: 14px; }
	.preview :global(.map svg) { max-width: 100%; height: auto; }
	.preview :global(.row) { display: flex; flex-wrap: wrap; gap: 8px; }
	.preview :global(.tile) { display: flex; flex-direction: column; align-items: center; font-size: 0.8em; }
	.preview :global(.card) { border: 1px solid; border-radius: 6px; padding: 8px; }
	.preview :global(.btn) { display: inline-block; padding: 3px 8px; border-radius: 4px; margin: 6px 6px 0 0; }
	@media (max-width: 700px) { .preview :global(.grid) { grid-template-columns: 1fr; } }
</style>
