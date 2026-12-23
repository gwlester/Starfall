<script lang="ts">
	// AWS: before anything else, a signed-in player agrees to the terms of service (Amazon's sign-up pages cannot ask).
	// The server refuses everything else until then (Server/app/terms.py).
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api, errorText } from '#lib/api.ts';
	import { TERMS_VERSION } from '#lib/terms.ts';
	import TermsText from './TermsText.svelte';

	let agreed = $state(false), busy = $state(false), err = $state('');
	async function agree(e: Event) {
		e.preventDefault();
		busy = true;
		try {
			const r = await api('/api/me/terms', { version: TERMS_VERSION });
			if (r.ok) await app.load();
			else err = errorText(r);
		} catch (x) {
			err = (x as Error).message;
		}
		busy = false;
	}
</script>

<main class="reading prose">
	<h2>Please agree to the terms of service</h2>
	<p>You need to agree before you can play. You are asked once, and again only if the terms change.</p>
	<div class="terms" role="region" aria-label="Terms of service"><TermsText /></div>
	<form onsubmit={agree}>
		<label><input type="checkbox" bind:checked={agreed} /> I am at least 13 years old, and I have read and agree to the terms of service.</label>
		<div class="row"><button class="primary" type="submit" disabled={!agreed || busy}>Continue</button></div>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
	</form>
	<p class="muted">If you do not agree, sign out, or delete your account on the <a href={resolve('/account')}>Account</a> page. <a href={resolve('/privacy')}>Privacy</a></p>
</main>

<style>
	.terms { border: 1px solid var(--border); border-radius: 8px; background: var(--panel); padding: 4px 14px; margin: 12px 0; }
</style>
