<script lang="ts">
	// Help: how to do things, showing only what this reader is allowed to do.
	import { page } from '$app/state';
	import { version } from '$app/env';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api } from '#lib/api.ts';
	import HelpTopics from '#lib/help/HelpTopics.svelte';
	import TryTutorial from '#lib/components/TryTutorial.svelte';
	import { TOPICS, allowed } from '#lib/help/topics.ts';

	const topics = $derived(TOPICS.filter((t) => allowed(t, app.helpRoles, app.devUsers.length > 0, app.aws ? 'aws' : 'local')));
	const open = $derived(page.url.hash.startsWith('#help-') ? page.url.hash.slice(6) : null);

	// The page, housekeeping, the game engine and the plugin are released one by one, so each has its own version.
	let others = $state<Record<string, string | null>>({});
	$effect(() => void api('/api/version').then((v) => (others = v), () => {}));
	const versions = $derived([['F', version], ['H', others.housekeeping], ['E', others.engine], ['P', others.plugin]]);
</script>

<main>
	<h1 class="title">Help</h1>
	{#if !app.me}
		<TryTutorial />
		<p class="muted"><a href={resolve('/')}>Sign in</a> to see help on playing.</p>
	{/if}
	{#if app.aws}<p class="card" data-testid="help-subscribe">{app.onSale ? 'A subscription gives you' : 'Subscriptions are coming soon'}: real-time games, more games a week, your own maps and themes, big games and more AI players.
		Playing stays free. <a href={resolve('/subscribe')}>{app.onSale ? 'About subscriptions' : 'What a subscription will give'}</a></p>{/if}
	<HelpTopics {topics} {open} />
	<p><a href={resolve('/')}>← Games</a> ·{#if app.aws} <a href={resolve('/terms')}>Terms of service</a> ·{/if} <a href={resolve('/privacy')}>Privacy</a> · <a href={resolve('/license')}>License and credits</a></p>
	<div class="muted ver" data-testid="version" title="F: the pages, H: the server, E: the game engine, P: Sun Barons' rules">
		Sun Barons version
		{#each versions as [part, v] (part)}<div>{part}: {v ?? '?'}</div>{/each}
	</div>
</main>
