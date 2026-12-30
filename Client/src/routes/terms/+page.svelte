<script lang="ts">
	// Terms of service. Anyone may read them. Only the AWS site has any; a server of your own shows none.
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import TermsText from '#lib/components/TermsText.svelte';
</script>

<svelte:head><title>Terms of service · Sun Barons</title></svelte:head>

<main class="prose">
	<h2>Terms of service</h2>
	{#if app.aws}<TermsText />{:else}<p>This server has no terms of service in the app. Ask whoever runs it about its rules.</p>{/if}
	<p class="links"><a href={resolve('/help')}>← Help</a> · <a href={resolve('/privacy')}>Privacy</a> · <a href={resolve('/license')}>License</a></p>
</main>
