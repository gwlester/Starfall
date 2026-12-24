<script lang="ts">
	// The "subscription needed" popup (ToDo 7): the server refused something a subscription allows.
	import { resolve } from '$app/paths';
	import { goto } from '$app/navigation';
	import { app } from '#lib/app.svelte.ts';

	let dlg: HTMLDialogElement | undefined = $state();
	$effect(() => {
		if (!dlg) return;
		if (app.needSub && !dlg.open) dlg.showModal();
		else if (!app.needSub && dlg.open) dlg.close();
	});
	const close = () => (app.needSub = '');
</script>

<dialog bind:this={dlg} onclose={close} aria-labelledby="need-sub-title">
	<h2 id="need-sub-title">A subscription is needed</h2>
	<p>{app.needSub.charAt(0).toUpperCase() + app.needSub.slice(1)}.</p>
	{#if !app.onSale}<p class="muted">Subscriptions are coming soon.</p>{/if}
	<div class="row">
		<button class="primary" onclick={() => { close(); goto(resolve('/subscribe')); }}>About subscriptions</button>
		<button onclick={close}>Close</button>
	</div>
</dialog>

<style>
	dialog { max-width: 30rem; background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 8px; }
	dialog::backdrop { background: rgb(0 0 0 / 0.5); }
</style>
