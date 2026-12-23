<script lang="ts">
	// "Try the tutorial" for someone without an account: becomes a guest and opens the lessons.
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';

	let msg = $state(''), busy = $state(false);
	async function go() {
		busy = true;
		msg = await app.startGuest();
		busy = false;
		if (!msg) await goto(resolve('/'));
	}
</script>

<div class="card try">
	<span class="grow"><b>Just looking?</b> Try the tutorial first, no account needed. Your lessons are kept in this browser for a week after you last play; create an account to keep them for good.</span>
	<button class="primary" onclick={go} disabled={busy}>Try the tutorial</button>
	{#if msg}<div class="err" role="alert">{msg}</div>{/if}
</div>

<style>
	.try { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin: 10px 0; }
	.grow { flex: 1; min-width: 14em; }
</style>
