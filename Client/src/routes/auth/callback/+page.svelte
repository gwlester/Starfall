<script lang="ts">
	// AWS: Cognito's sign-in pages come back here with a code (ToDo 6).
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api } from '#lib/api.ts';
	import { finishSignIn, signIn } from '#lib/cognito.ts';

	let error = $state('');
	onMount(async () => {
		const r = await finishSignIn(new URLSearchParams(location.search));
		if (r.error) return (error = r.error);
		app.expired = false;
		await app.load();
		if (r.guest && app.me && !app.guest) await api('/api/me/claim_guest', { token: r.guest }); // bring the lessons along
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		await goto(r.back || resolve('/'), { replaceState: true });
	});
</script>

<main class="narrow">
	{#if error}
		<h2>Not signed in</h2>
		<p class="err" role="alert">{error}</p>
		<p><button class="primary" onclick={() => signIn({ back: '/' })}>Try again</button> <a href={resolve('/')}>Games</a></p>
	{:else}
		<p class="muted">Signing in…</p>
	{/if}
</main>
