<script lang="ts">
	// What a subscription gives, and the sale itself (ToDo 7a): FastSpring's checkout opens over this page.
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { accountPage, checkout, claim, type Sale } from '#lib/billing.ts';
	import { when } from '#lib/lobby.ts';
	const p = $derived(app.plan);
	const sale = $derived<Sale | null>(p?.billing || null);

	let busy = $state(false), msg = $state(''), bad = $state(false);
	async function buy(s: Sale) {
		busy = true;
		msg = '';
		bad = false;
		try {
			const order = await checkout(s);
			if (order) {
				msg = 'Thank you! Turning on your subscription…';
				const done = await claim(s, order);
				await app.load();
				bad = !done && !(app.plan?.subscribed && app.bought);
				msg = bad ? `Your payment went through, but your subscription is not on yet. It should be within the hour; if not, tell us with Feedback and give this order number: ${order}`
					: 'Thank you! Your subscription is on.';
			}
		} catch (e) {
			bad = true;
			msg = (e as Error).message;
		}
		busy = false;
	}
</script>

<main>
	<h1 class="title">{app.onSale || !app.aws ? 'Subscriptions' : 'Subscriptions are coming soon'}</h1>
	{#if !app.aws}
		<p>On this server everything is free: there are no subscriptions here.</p>
	{:else}
		<div class="panels">
		<section>
		{#if p?.subscribed}<p class="ok" data-testid="subscribed">You are subscribed until {when(p.subscribed_until)}.</p>{/if}
		{#if msg}<p class={bad ? 'err' : 'ok'} role={bad ? 'alert' : 'status'} data-testid="buy-msg">{msg}</p>{/if}
		{#if sale}
			<div class="card" data-testid="sale">
				{#if app.cloud.subscriptions !== 'live'}<p class="due">Being tested: only admins see this, and no money is taken.</p>{/if}
				{#if !p?.subscribed || !app.bought}
					{#if p?.subscribed}<p data-testid="gift">Your subscription is a gift from the admins. You can buy your own at any time: its year starts on the day you pay, not when the gift ends.</p>{/if}
					<p><b>{sale.price}</b>, plus tax where it applies. To renew it by itself every year, tick <i>Securely save payment details</i> in the checkout
						(before each renewal FastSpring reminds you by email, and we remind you in Sun Barons);
						otherwise it ends after a year unless you pay again.</p>
					<p><button class="primary" disabled={busy} onclick={() => buy(sale)}>{busy ? 'Checkout is open…' : 'Subscribe'}</button></p>
				{/if}
				{#if app.bought && p?.subscribed}<p class="due" data-testid="renews">{p.bought === 'canceled' ? `You cancelled it. You keep your subscription until ${when(p.subscribed_until)}, and you won't be charged again.` : p.renews ? 'It renews by itself each year until you cancel. Before each renewal you get a reminder by email from FastSpring, and a message in Sun Barons 45 and 15 days ahead.' : 'It does not renew by itself: to go on, pay for the next year on FastSpring\'s page. You get a message in Sun Barons 30, 15 and 7 days before it is up, and on the day.'}</p>{/if}
				{#if p?.bought}<p><a href={accountPage(sale)} target="_blank" rel="noopener">Manage your subscription</a>: cancel, change the card or see receipts, on FastSpring's page.</p>{/if}
				<p class="muted">Payments are handled by FastSpring, which sells the subscription; Sun Barons never sees your card.
					Cancel at any time: you keep the subscription to the end of the year you paid for.</p>
			</div>
		{:else if app.onSale && !app.me}
			<p><a href={resolve('/')}>Sign in</a> to subscribe.</p>
		{/if}
		</section>
		<section>
		<h3>A subscription {app.onSale ? 'gives' : 'will give'} you</h3>
		<ul>
			<li><b>Real-time games</b>: turns of 1 to 15 minutes, played in one sitting. Every player in one needs a subscription.</li>
			<li><b>More games</b>: create as many as you like (free accounts create one new game a week).</li>
			<li><b>Your own star maps and themes</b>: make, save and share them in the map editor and on the Themes page.</li>
			<li><b>Big games</b>: more than 6 players, and maps of 200 stars or more.</li>
			<li><b>More AI players</b>: up to the map's limit (free: 3 in a game).</li>
		</ul>
		<p>Only the creator needs a subscription for the creators' extras: anyone can join and play their games.</p>
		</section>
		<section>
		<h3>Free for everyone, always</h3>
		<p>Joining and playing multi-day games, the tutorial (also as a guest), every rules option, the built-in looks,
			chat, invitation links and invitation-only games, quick games, help and accessibility settings, passkeys, playing on
			any public map or in any theme, a one-off random map when you create a game, and deleting your account.</p>
		{#if !app.onSale}<p class="muted">No price or date yet. Nothing to do now: this page will have the Subscribe button when it is ready.</p>{/if}
		</section>
		</div>
	{/if}
	<p><a href={resolve('/')}>← Games</a> · <a href={resolve('/help')}>Help</a></p>
</main>
