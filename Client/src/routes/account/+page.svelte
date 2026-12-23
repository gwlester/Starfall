<script lang="ts">
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api, errorText } from '#lib/api.ts';
	import { ART_SETS } from '#lib/art/sets.js';

	let current = $state(''), next = $state(''), msg = $state(''), ok = $state(false);

	async function change(e: Event) {
		e.preventDefault();
		const r = await api('/api/me/password', { current, new: next });
		ok = !!r.ok;
		msg = r.ok ? 'Password changed.' : errorText(r);
	}
</script>

<main class="narrow">
	<h2>Your account</h2>
	<div class="card">Name <b>{app.me.name}</b><br />
		<span class="muted">{app.me.email || 'no email'} · roles: {(app.me.roles || []).join(', ') || 'none'}</span></div>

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
