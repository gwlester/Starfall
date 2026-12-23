<script lang="ts">
	// "Subscriptions coming soon" (ToDo 6 and 7): what a subscription will give, until the sale is built (ToDo 7a).
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { when } from '#lib/lobby.ts';
	const p = $derived(app.plan);
</script>

<main class="narrow">
	<h2>Subscriptions are coming soon</h2>
	{#if !app.aws}
		<p>On this server everything is free: there are no subscriptions here.</p>
	{:else}
		{#if p?.subscribed}<p class="ok" data-testid="subscribed">You are subscribed until {when(p.subscribed_until)}.</p>{/if}
		<p>A subscription, monthly or yearly, will give you:</p>
		<ul>
			<li><b>Real-time games</b>: turns of 1 to 15 minutes, played in one sitting. Every player in one needs a subscription.</li>
			<li><b>More games</b>: create as many as you like (free accounts create one new game a week).</li>
			<li><b>Your own star maps and themes</b>: make, save and share them in the map editor and on the Themes page.</li>
			<li><b>Big games</b>: more than 6 players, and maps of 200 stars or more.</li>
			<li><b>More AI players</b>: up to the map's limit (free: 3 in a game).</li>
		</ul>
		<p>Only the creator needs a subscription for the creators' extras: anyone can join and play their games.</p>
		<h3>Free for everyone, always</h3>
		<p>Joining and playing multi-day games, the tutorial (also as a guest), every rules option, the built-in looks,
			chat, invitation links and invitation-only games, quick games, help and accessibility settings, passkeys, playing on
			any public map or in any theme, a one-off random map when you create a game, and deleting your account.</p>
		<p class="muted">No price or date yet. Nothing to do now: this page will have the Subscribe button when it is ready.</p>
	{/if}
	<p><a href={resolve('/')}>← Games</a> · <a href={resolve('/help')}>Help</a></p>
</main>
