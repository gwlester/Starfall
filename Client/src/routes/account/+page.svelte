<script lang="ts">
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api, errorText } from '#lib/api.ts';
	import { ART_SETS } from '#lib/art/sets.js';

	let display = $state(app.me?.display || app.me?.name || ''), dMsg = $state(''), dOk = $state(false);
	let current = $state(''), next = $state(''), msg = $state(''), ok = $state(false);

	async function rename(e: Event) {
		e.preventDefault();
		const r = await api('/api/me/display', { display });
		dOk = !!r.ok;
		if (r.ok) { app.me = r.user; display = r.user.display; }
		dMsg = r.ok ? 'Display name changed.' : errorText(r);
	}
	async function change(e: Event) {
		e.preventDefault();
		const r = await api('/api/me/password', { current, new: next });
		ok = !!r.ok;
		msg = r.ok ? 'Password changed.' : errorText(r);
	}
</script>

<main class="narrow">
	<h2>Your account</h2>
	<div class="card">User name (to sign in) <b>{app.me.name}</b><br />
		<span class="muted">{app.me.email || 'no email'} · roles: {(app.me.roles || []).join(', ') || 'none'}</span></div>

	<h2>Display name</h2>
	<form onsubmit={rename}>
		<div class="row"><input bind:value={display} maxlength="32" aria-label="display name" />
			<button type="submit">Save</button></div>
		<p class="muted">What other players see. You still sign in with your user name.</p>
		{#if dMsg}<div class={dOk ? 'ok' : 'err'} role="status">{dMsg}</div>{/if}
	</form>

	<h2>Look</h2>
	<div class="row">
		<label for="art">Art set</label>
		<select id="art" value={app.artId} onchange={(e) => app.setArt(e.currentTarget.value)}>
			<option value="">as each game's creator chose (default: Minimalistic)</option>
			{#each ART_SETS as a (a.id)}<option value={a.id}>{a.name}</option>{/each}
		</select>
	</div>
	<div class="row">
		<label for="scale">Text size</label>
		<select id="scale" value={app.scale} onchange={(e) => app.setScale(e.currentTarget.value)}>
			<option value="1">normal</option><option value="1.2">large</option>
		</select>
	</div>
	<p class="muted">These apply on this device only. <a href={resolve('/art')}>See the art sets</a>.</p>

	{#if app.me.system_auth}
		<p class="muted">You sign in with this computer's account password (PAM). Change it there.</p>
	{:else}
		<h2>Change password</h2>
		<form onsubmit={change}>
			<div class="row"><input type="password" bind:value={current} placeholder="current password" autocomplete="current-password" aria-label="current password" /></div>
			<div class="row"><input type="password" bind:value={next} placeholder="new password (8 or more)" autocomplete="new-password" aria-label="new password" /></div>
			<div class="row"><button class="primary" type="submit">Change</button></div>
			{#if msg}<div class={ok ? 'ok' : 'err'} role="status">{msg}</div>{/if}
		</form>
	{/if}
	<p><a href={resolve('/')}>← Games</a></p>
</main>

<style>
	label { min-width: 90px; color: var(--muted); }
</style>
