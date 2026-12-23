<script lang="ts">
	// While the new client is being built (R40-2), screens it does not have yet open the old page.
	import { onMount } from 'svelte';
	import { oldLink } from '#lib/session.ts';
	let { url, what }: { url: string; what: string } = $props();
	onMount(() => location.replace(oldLink(url)));
</script>

<main><p class="muted">The new {what} is not built yet; opening the old one… <a href={oldLink(url)}>Open it</a></p></main>
