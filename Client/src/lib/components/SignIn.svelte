<script lang="ts">
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api, errorText } from '#lib/api.ts';
	import { setToken } from '#lib/session.ts';
	import TryTutorial from './TryTutorial.svelte';
	import PasswordInput from './PasswordInput.svelte';
	import { credentialJson, passkeyError, passkeysHere, requestOptions } from '#lib/passkey.ts';
	import * as cognito from '#lib/cognito.ts';

	let { tutorial = true }: { tutorial?: boolean } = $props();
	let name = $state(''), password = $state(''), siMsg = $state('');
	let suName = $state(''), suDisplay = $state(''), suMail = $state(''), suPw = $state(''), suMsg = $state('');
	const expired = app.expired || (typeof location !== 'undefined' && location.hash === '#expired');

	async function signIn(e: Event) {
		e.preventDefault();
		const r = await api('/api/signin', { name, password });
		if (r.ok) { setToken(r.token); app.expired = false; await app.load(); } else siMsg = errorText(r);
	}
	const here = passkeysHere();
	async function passkey() {
		siMsg = '';
		const b = await api('/api/passkey/begin', {});
		if (!b.ok) return (siMsg = errorText(b));
		try {
			const c = (await navigator.credentials.get({ publicKey: requestOptions(b.options) })) as PublicKeyCredential;
			const r = await api('/api/passkey/finish', { id: b.id, credential: credentialJson(c) });
			if (r.ok) { setToken(r.token); app.expired = false; await app.load(); } else siMsg = errorText(r);
		} catch (e) {
			siMsg = passkeyError(e);
		}
	}
	async function signUp(e: Event) {
		e.preventDefault();
		const r = await api('/api/signup', { name: suName, display: suDisplay, email: suMail, password: suPw });
		if (r.ok) { setToken(r.token); await app.load(); } else suMsg = errorText(r);
	}
</script>

<div class="signin">
	{#if app.guest}
		<h2>Create an account to keep your lessons</h2>
		<p class="muted">As a guest you can do the lessons only, and they are deleted a week after you last play. An account keeps them, and lets you join games.</p>
	{:else if tutorial}
		<TryTutorial />
	{/if}
	{#if expired}
		<p class="due">{app.aws ? 'You were signed out.' : `Your session ended (after ${app.sessionMinutes} minutes without activity).`} Please sign in again.</p>
	{/if}
	<div class="panels">
	{#if app.aws}
	<section>
	<h2>{app.guest ? 'Keep your lessons' : 'Sign in'}</h2>
	<p class="muted">With a password, a passkey, or your Google or Facebook account.{#if app.guest} Your guest lessons move to the account you sign in to.{/if}</p>
	<div class="row"><button class="primary" onclick={() => cognito.signIn()}>Sign in</button>
		<button onclick={() => cognito.signIn({ signup: true })}>Create an account</button></div>
	<p class="muted">A new account can join games and create its own. Free accounts create one new game a week;
		<a href={resolve('/subscribe')}>subscriptions</a> {app.onSale ? 'remove the limits' : 'are coming soon'}. You are asked to agree to the <a href={resolve('/terms')}>terms of service</a> when you first sign in.</p>
	</section>
	{:else}
	<section>
	<h2>Sign in{#if app.guest} <span class="muted">(if you already have an account: your guest lessons are not moved to it)</span>{/if}</h2>
	<form onsubmit={signIn}>
		<div class="row"><input bind:value={name} placeholder="user name" autocomplete="username" aria-label="user name" /></div>
		<div class="row"><PasswordInput bind:value={password} placeholder="password" label="password" /></div>
		<div class="row"><button class="primary" type="submit">Sign in</button>{#if here}<button type="button" onclick={passkey}>Sign in with a passkey</button>{/if}</div>
		{#if siMsg}<div class="err" role="alert">{siMsg}</div>{/if}
	</form>
	</section>
	<section>
	<h2>{app.guest ? 'Create an account' : 'New here? Create an account'}</h2>
	<form onsubmit={signUp}>
		<div class="row"><input bind:value={suName} placeholder="user name (3-24 letters, digits . _ -)" autocomplete="username" aria-label="new user name" /></div>
		<div class="row"><input bind:value={suDisplay} placeholder="display name: what other players see (optional)" maxlength="32" autocomplete="nickname" aria-label="display name" /></div>
		<div class="row"><input bind:value={suMail} type="email" placeholder="email" autocomplete="email" aria-label="email" /></div>
		<div class="row"><PasswordInput bind:value={suPw} placeholder="password (8 or more characters)" autocomplete="new-password" label="new password" /></div>
		<div class="row"><button type="submit">Create account</button></div>
		{#if suMsg}<div class="err" role="alert">{suMsg}</div>{/if}
	</form>
	<p class="muted">A new account can join games that have not started. An admin can give you more (see games in play, create games).</p>
	</section>
	{/if}
	</div>
	{#if app.devUsers.length}<p class="muted">Dev server: or pick a test user at the top right.</p>{/if}
	<p class="muted">{#if app.aws}<a href={resolve('/terms')}>Terms of service</a> · {/if}<a href={resolve('/privacy')}>Privacy</a> · <a href={resolve('/license')}>License and credits</a> · <a href={resolve('/help')}>Help</a></p>
</div>

<style>
	.signin :global(input) { width: 100%; }
	.signin .row > :global(.pw) { flex: 1; }
</style>
