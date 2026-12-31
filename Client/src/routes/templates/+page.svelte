<script lang="ts">
	// A creator's templates: settings kept under a name. See them, create a game from one, edit, rename, duplicate and delete.
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import { api, errorText, type Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { newName, settingsList, templateText, terranGoal, when } from '#lib/lobby.ts';

	type Template = { name: string; form: Json; time: number };
	let list = $state<Template[] | null>(null), O = $state<Json | null>(null), msg = $state(''), bad = $state(false), busy = $state(false);
	let renaming = $state(''), to = $state('');
	const say = (t: string, b = false) => ((msg = t), (bad = b));
	const names = $derived(Object.fromEntries([...(O?.optional_rules || []), ...(O?.win_conditions || [])].map((r: Json) => [r.id, r.name || r.id])));
	/** The settings, with how many terran planets win on that map. */
	const told = (f: Json): Json => ({ ...f.settings, terran_goal: terranGoal(O!, f.random_stars ? null : f.settings.map_id, f.random_stars), terran_about: !!f.random_stars });
	onMount(async () => {
		if (!app.can('creator')) return;
		try {
			const [t, o] = await Promise.all([api('/api/me/templates'), api('/api/options')]);
			if (!t.templates) return say(errorText(t), true);
			O = o;
			list = t.templates;
		} catch (e) {
			say((e as Error).message, true);
		}
	});
	async function change(path: string, body: Json, done: string) {
		busy = true;
		try {
			const r = await api(path, body);
			if (r.ok) (list = r.templates), (renaming = '');
			say(r.ok ? done : errorText(r), !r.ok);
		} catch (e) {
			say((e as Error).message, true);
		}
		busy = false;
	}
	const rename = (t: Template) => change('/api/me/templates', { name: to, was: t.name }, `'${t.name}' is now called '${to.trim()}'.`);
	function duplicate(t: Template) {
		const name = newName(t.name, list!.map((x) => x.name));
		return change('/api/me/templates', { name, form: t.form }, `'${name}' is a copy of '${t.name}'.`);
	}
	const drop = (t: Template) => confirm(`Delete your template '${t.name}'? Games made from it stay as they are.`) && change('/api/me/templates/delete', { name: t.name }, `'${t.name}' is deleted.`);
	const link = (what: string, name: string) => `${resolve('/create')}?${what}=${encodeURIComponent(name)}`;
</script>

<main>
	<p><a href={resolve('/')}>← Games</a></p>
	<h1 class="title">Your templates</h1>
	{#if !app.can('creator')}
		<p class="muted">Ask an admin for the creator role to create games.</p>
	{:else}
		<p class="muted">Game settings you keep under a name, to create games from. Only you see them. Changing or deleting one does not change games made from it. <a href={resolve('/help') + '#help-again'}>Help</a></p>
		{#if msg}<p class={bad ? 'err' : 'muted'} role={bad ? 'alert' : 'status'} data-testid="said">{msg}</p>{/if}
		{#if list && O}
			{#each list as t (t.name)}
				<div class="card" data-template={t.name}>
					{#if renaming === t.name}
						<form class="row" onsubmit={(e) => { e.preventDefault(); rename(t); }}>
							<label>New name <input maxlength="60" bind:value={to} /></label>
							<button class="primary" disabled={busy || !to.trim()}>Save the name</button><button type="button" onclick={() => (renaming = '')}>Cancel</button>
						</form>
					{:else}<b>{t.name}</b> <span class="muted">· saved {when(t.time)}</span>{/if}
					<div>{templateText(t.form, O.maps)}</div>
					<details><summary>All settings</summary>
						<dl>{#each settingsList(told(t.form), undefined, names) as [k, v] (k)}<dt>{k}</dt><dd>{v}</dd>{/each}{#if t.form.description}<dt>Description</dt><dd class="about">{t.form.description}</dd>{/if}</dl></details>
					<div class="row">
						<a class="button primary" href={link('template', t.name)}>Create a game</a>
						<a class="button" href={link('edit', t.name)}>Edit</a>
						<button disabled={busy} onclick={() => ((renaming = t.name), (to = t.name))}>Rename</button>
						<button disabled={busy} onclick={() => duplicate(t)}>Duplicate</button>
						<button disabled={busy} onclick={() => drop(t)}>Delete</button>
					</div>
				</div>
			{:else}
				<p>None yet. To save one, make your settings on the <a href={resolve('/create')}>create page</a> and give them a name at the bottom of it. Or open the <b>Details</b> page of a game and press <b>Create a game like this one</b>, then save them there.</p>
			{/each}
		{:else if !msg}<p class="muted">Loading…</p>{/if}
	{/if}
</main>

<style>
	dl { display: grid; grid-template-columns: minmax(110px, 260px) 1fr; gap: 2px 12px; margin: 6px 0; }
	dt { color: var(--muted); }
	dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
	.about { white-space: pre-wrap; }
	.card { margin-bottom: 8px; }
</style>
