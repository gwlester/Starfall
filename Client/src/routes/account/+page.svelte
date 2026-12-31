<script lang="ts">
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api, errorText } from '#lib/api.ts';
	import { ART_SETS } from '#lib/art/sets.js';
	import PasswordInput from '#lib/components/PasswordInput.svelte';
	import { creationOptions, credentialJson, passkeyError, passkeysHere } from '#lib/passkey.ts';
	import { when } from '#lib/lobby.ts';
	import type { Json } from '#lib/api.ts';
	import { RECORD } from '#lib/lobby.ts';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { setToken } from '#lib/session.ts';
	import { accountPage } from '#lib/billing.ts';
	import * as cognito from '#lib/cognito.ts';

	// AWS (ToDo 6): Cognito keeps the passwords and passkeys; people who sign in with Google or Facebook have neither here.
	const viaOther = $derived(app.aws && app.me?.via && app.me.via !== 'cognito');
	const provider = $derived(app.me?.via === 'facebook' ? 'Facebook' : 'Google');
	let reauth = $state(false);

	let delPw = $state(''), delMsg = $state('');
	async function deleteAccount(e: Event) {
		e.preventDefault();
		if (!confirm('Delete your account for good? Your games in play are given up, and this cannot be undone.')) return;
		const r = await api('/api/me/delete', { password: delPw });
		if (!r.ok) return ((reauth = !!r.reauth), (delMsg = errorText(r)));
		setToken(null);
		app.me = null;
		if (app.aws) return cognito.signOut();
		await goto(resolve('/'));
	}

	let keys = $state<{ id: string; name: string; created: number; last_used: number | null }[]>([]), keysOn = $state(true);
	let keyName = $state(''), kMsg = $state(''), kOk = $state(false);
	const here = passkeysHere();
	async function loadKeys() {
		if (app.aws) {
			if (viaOther) return;
			try {
				const r = await cognito.idp('ListWebAuthnCredentials', { MaxResults: 20 });
				keys = (r.Credentials || []).map((c: Json) => ({ id: c.CredentialId, name: c.FriendlyCredentialName || 'passkey', created: c.CreatedAt, last_used: null }));
			} catch (e) {
				kMsg = (e as Error).message;
			}
			return;
		}
		const r = await api('/api/me/passkeys');
		keys = r.passkeys || [];
		keysOn = r.available !== false;
	}
	async function addCognitoKey() {
		const b = await cognito.idp('StartWebAuthnRegistration');
		const c = (await navigator.credentials.create({ publicKey: creationOptions(b.CredentialCreationOptions) })) as PublicKeyCredential;
		await cognito.idp('CompleteWebAuthnRegistration', { Credential: credentialJson(c) });
		await loadKeys();
		kOk = true;
		kMsg = 'Passkey added. Next time, choose "passkey" on the sign-in page.';
	}
	let record = $state<Json | null>(null);
	onMount(() => { api('/api/me/record').then((r) => { if (r.people) record = r; }, () => {}); });
	async function findable(e: Event & { currentTarget: HTMLInputElement }) {
		const box = e.currentTarget, r = await api('/api/me/findable', { on: box.checked });
		if (r.ok) app.me = { ...app.me, findable: r.findable };
		else box.checked = !box.checked;
	}
	onMount(loadKeys);
	async function addKey() {
		kMsg = '';
		if (app.aws) {
			try {
				await addCognitoKey();
			} catch (e) {
				kOk = false;
				kMsg = passkeyError(e);
			}
			return;
		}
		const b = await api('/api/me/passkeys/begin', {});
		if (!b.ok) return ((kOk = false), (kMsg = errorText(b)));
		try {
			const c = (await navigator.credentials.create({ publicKey: creationOptions(b.options) })) as PublicKeyCredential;
			const r = await api('/api/me/passkeys/finish', { id: b.id, credential: credentialJson(c), name: keyName });
			kOk = !!r.ok;
			kMsg = r.ok ? 'Passkey added. Next time, press "Sign in with a passkey".' : errorText(r);
			if (r.ok) (keys = r.passkeys), (keyName = '');
		} catch (e) {
			kOk = false;
			kMsg = passkeyError(e);
		}
	}
	async function removeKey(id: string, name: string) {
		if (!confirm(`Remove the passkey "${name}"? It stops working here (delete it from the device too).`)) return;
		if (app.aws) {
			try {
				await cognito.idp('DeleteWebAuthnCredential', { CredentialId: id });
			} catch (e) {
				kMsg = (e as Error).message;
			}
			return loadKeys();
		}
		const r = await api('/api/me/passkeys/delete', { id });
		if (r.ok) keys = r.passkeys;
	}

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
		if (app.aws) {
			try {
				await cognito.idp('ChangePassword', { PreviousPassword: current, ProposedPassword: next });
				ok = true;
				msg = 'Password changed.';
				current = next = '';
			} catch (err) {
				ok = false;
				msg = (err as Error).message;
			}
			return;
		}
		const r = await api('/api/me/password', { current, new: next });
		ok = !!r.ok;
		msg = r.ok ? 'Password changed.' : errorText(r);
	}
</script>

<main>
	<div class="panels">
	<section>
	<h1 class="title">Your account</h1>
	<div class="card">User name (to sign in) <b>{app.me.name}</b><br />
		<span class="muted">{app.me.email || 'no email'} · roles: {(app.me.roles || []).join(', ') || 'none'}{#if viaOther} · signs in with {provider}{/if}</span></div>
	</section>
	<section data-testid="findable">
	<h2>Being invited</h2>
	<label><input type="checkbox" checked={app.me.findable} onchange={findable} /> Creators of games can find me to invite me</label>
	<p class="muted">They search by the beginning of the name you sign in with or the one others see, and see both, nothing else. Without this, only someone who knows your exact user name can invite you.</p>
	</section>
	{#if record}
	<section data-testid="record">
	<h2>Your games so far</h2>
	<table class="rec"><thead><tr><th></th><th>Against people</th><th>Solo</th></tr></thead><tbody>
		{#each RECORD as [name, of] (name)}<tr><th>{name}</th><td>{of(record.people)}</td><td>{of(record.solo)}</td></tr>{/each}
	</tbody></table>
	<p class="muted">Games you finished or left. Lessons do not count, nor games that were deleted or ended by an admin. Before a game starts, others see how many games against people you have played, won and left.</p>
	</section>
	{/if}
	{#if app.aws}
	<section>
	<h2>Plan</h2>
	{#if app.plan?.subscribed}
		<div class="card" data-testid="plan">Subscribed until <b>{when(app.plan.subscribed_until)}</b>
			{#if app.bought}<br /><b class="renews" data-testid="renews">{app.plan.bought === 'canceled' ? `You cancelled it. You keep your subscription until ${when(app.plan.subscribed_until)}, and you won't be charged again.` : app.plan.renews ? 'It renews by itself.' : 'It does not renew by itself.'}</b>{/if}</div>
		{#if app.plan.bought && app.plan.billing}<p><a href={accountPage(app.plan.billing)} target="_blank" rel="noopener">Manage your subscription</a>
			<span class="muted">(cancel, change the card, receipts; FastSpring's page)</span></p>{/if}
		{#if app.plan.billing && !app.bought}<p data-testid="gift">A gift from the admins. To go on after it, <a href={resolve('/subscribe')}>buy a subscription</a>.</p>{/if}
	{:else}
		<div class="card" data-testid="plan">Free account
			<span class="muted">· {app.plan?.next_free_game ? `your next free game: ${when(app.plan.next_free_game)}` : 'you can create a game now'}</span></div>
		<p class="muted">Free: one new game a week, multi-day games, up to {app.plan?.free_ai_seats} AI players, {app.plan?.big_players} players and {app.plan?.big_stars - 1} stars.
			<a href={resolve('/subscribe')}>Subscriptions</a>{app.soon} remove the limits.</p>
	{/if}
	</section>
	{/if}
	<section>
	<h2>Display name</h2>
	<form onsubmit={rename}>
		<div class="row"><input bind:value={display} maxlength="32" aria-label="display name" />
			<button type="submit">Save</button></div>
		<p class="muted">What other players see. You still sign in with your user name.</p>
		{#if dMsg}<div class={dOk ? 'ok' : 'err'} role="status">{dMsg}</div>{/if}
	</form>
	</section>
	<section>
	<h2>Look</h2>
	<div class="row">
		<label for="art">Account look</label>
		<select id="art" value={app.artId} onchange={(e) => app.setArt(e.currentTarget.value)}>
			<option value="">default (Minimalistic)</option>
			{#each ART_SETS as a (a.id)}<option value={a.id}>{a.name}</option>{/each}
		</select>
	</div>
	<div class="row">
		<label for="scale">Text size</label>
		<select id="scale" value={app.scale} onchange={(e) => app.setScale(e.currentTarget.value)}>
			<option value="1">normal</option><option value="1.2">large</option>
		</select>
	</div>
	<p class="muted">Your Account look is used on every page and in games, except a game whose creator picked a look for it. These settings apply on this device only. <a href={resolve('/art')}>See the art sets</a>.</p>
	</section>
	<section>
	{#if viaOther}
		<h2>Password</h2>
		<p class="muted">You sign in with your {provider} account: Sun Barons has no password for you. Your {provider} password and passkeys are managed by {provider}.</p>
	{:else if app.me.system_auth}
		<p class="muted">You sign in with this computer's account password (PAM). Change it there.</p>
	{:else}
		<h2>Change password</h2>
		<form onsubmit={change}>
			<div class="row"><PasswordInput bind:value={current} placeholder="current password" label="current password" /></div>
			<div class="row"><PasswordInput bind:value={next} placeholder="new password (8 or more)" autocomplete="new-password" label="new password" /></div>
			<div class="row"><button class="primary" type="submit">Change</button></div>
			{#if msg}<div class={ok ? 'ok' : 'err'} role="status">{msg}</div>{/if}
		</form>
	{/if}
	</section>
	{#if !viaOther}
	<section>
	<h2>Passkeys</h2>
	<p class="muted">Sign in with your phone, fingerprint, face or security key instead of typing your password. Your password still works.</p>
	{#each keys as k (k.id)}
		<div class="row" data-passkey={k.name}><b>{k.name}</b> <span class="muted">added {when(k.created)} · {k.last_used ? 'last used ' + when(k.last_used) : 'not used yet'}</span>
			<button onclick={() => removeKey(k.id, k.name)}>Remove</button></div>
	{:else}<p class="muted">None yet.</p>{/each}
	{#if !keysOn}
		<p class="muted">Passkeys are not installed on this server.</p>
	{:else if !here}
		<p class="muted">Passkeys need a secure address: open Sun Barons at https://&lt;the server's name&gt; (or http://localhost on the server itself), not at a bare IP address.</p>
	{:else}
		<div class="row"><input bind:value={keyName} placeholder="name, like 'my phone'" maxlength="40" aria-label="passkey name" /><button onclick={addKey}>Add a passkey</button></div>
	{/if}
	{#if kMsg}<div class={kOk ? 'ok' : 'err'} role="status" data-testid="passkey-msg">{kMsg}</div>{/if}
	</section>
	{/if}
	<section>
	<h2>Delete my account</h2>
	<p class="muted">Removes your account, your private maps and themes, your lessons and the games you created that have not started.
		In games in play your seat is given up (the game's rule for a player who leaves applies); in finished games, chat and public maps you appear as "former player".
		Accounts with no sign-in for 6 months are deleted the same way. <a href={resolve('/privacy')}>Privacy</a></p>
	{#if app.plan?.renews}<p class="due" data-testid="still-paying">Your subscription renews by itself: cancel it first (Manage your subscription, above), or FastSpring goes on charging you.</p>{/if}
	<form onsubmit={deleteAccount} id="delete">
		<div class="row">{#if !app.aws}<PasswordInput bind:value={delPw} placeholder={app.me.system_auth ? "this computer's password" : 'your password'} label="password to delete the account" />{/if}
			<button class="danger" type="submit">Delete my account</button></div>
		{#if delMsg}<div class="err" role="alert">{delMsg}</div>{/if}
		{#if reauth}<div class="row"><button type="button" onclick={() => cognito.signIn({ again: true, back: '/account#delete' })}>Sign in again</button></div>{/if}
	</form>
	</section>
	</div>
	<p><a href={resolve('/')}>← Games</a></p>
</main>

<style>
	.rec th { text-align: left; font-weight: normal; color: var(--muted); padding: 2px 16px 2px 0; }
	.rec td { padding: 2px 16px 2px 0; }
	label { min-width: 90px; color: var(--muted); }
	.panels .row > input, .panels .row > select, .panels .row > :global(.pw) { flex: 1; min-width: 0; }
</style>
