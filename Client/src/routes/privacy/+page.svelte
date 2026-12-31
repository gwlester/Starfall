<script lang="ts">
	// Privacy (R44-6): what this server keeps, for how long, and how to remove it. Anyone may read it.
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
</script>

<svelte:head><title>Privacy · Sun Barons</title></svelte:head>

<main class="prose">
	<h1 class="title">Privacy</h1>
	<p class="muted">This page describes this Sun Barons server. Last changed 24 December 2026.</p>

	<h3>What is kept</h3>
	<ul>
		<li><b>Your account:</b> user name, display name, email address, roles, when it was made and when you last signed in. While you wait for a real-time game to start: when you were last on the site (kept for a day).</li>
		{#if app.aws}
		<li><b>Sign-in:</b> handled by Amazon Cognito (part of Amazon Web Services, AWS), which keeps your password (as a hash it cannot read back) or your passkey's public key.
			If you sign in with Google or Facebook, they tell Sun Barons your account id, name and email address, and nothing else; Sun Barons never sees your password there.
			A sign-in leaves tokens in your browser's storage. Sun Barons sets no cookies; the sign-in pages use Cognito's own cookies to remember the sign-in.</li>
		{:else}
		<li><b>Sign-in:</b> your password only as a salted hash (it cannot be read back); for a passkey only its public key and the name you gave it.
			A sign-in leaves a random token in your browser's storage. There are no cookies.</li>
		{/if}
		<li><b>Your play:</b> the games you are in, descriptions you write for games, your orders, chat messages, feedback you send, announcements for you, and messages the admins send you (with when you read them).</li>
		<li><b>Being found:</b> people who create games can look for players to invite by the beginning of a user name or display name, and see those two names. You can turn that off on the Account page.</li>
		<li><b>Templates:</b> the game settings you save under a name. Only you see them.</li>
		<li><b>Your record:</b> for each game you finished or left: whether you won, your points and place, and whether you resigned or were removed. It stays after the game is deleted. You see it on the Account page. Before a game starts, those who look at it see how many games against people you have played, won and left.</li>
		<li><b>Your creations:</b> star maps and themes you save.</li>
		{#if app.aws}
		<li><b>Terms of service:</b> which version you last agreed to, when, and from which internet (IP) address. Only the admins see it, and it is deleted with your account.</li>
		<li><b>Subscription:</b> whether, and until when, your account is subscribed.</li>
		{#if app.onSale}<li><b>Payments:</b> FastSpring sells the subscription and handles the payment, under its own <a href="https://fastspring.com/privacy/" rel="noopener" target="_blank">privacy policy</a>.
			It gets your name, email address and card or other payment details from you, and from us only a code that stands for your account. We never see your card.
			We keep the subscription's number, its state and its end date, and can see your order in FastSpring. Its checkout is loaded only on the Subscribe page, when you press Subscribe, and may use its own cookies.</li>{/if}
		<li><b>The server log:</b> each request (what was asked, when, by which user name), kept 30 days. AWS's own network services see your address to deliver the pages.</li>
		{:else}
		<li><b>The server log:</b> each request (what was asked, when, by which user name). It does not record your address and is emptied each time the server starts.</li>
		{/if}
		<li><b>Guests:</b> when you try the tutorial as a guest, your address is held in memory for an hour, to limit how many guests one place can make.</li>
	</ul>

	<h3>What it is used for</h3>
	<ul>
		<li>Running the games and showing you what you are allowed to see. Your email is visible only to the server's admins; Sun Barons sends no email{app.aws ? ` (Cognito sends the codes to check your address or reset your password${app.onSale ? ', and FastSpring sends receipts and renewal reminders to subscribers' : ''})` : ''}.</li>
		{#if app.aws}<li>Everything is stored with AWS in the United States, which runs the service for Sun Barons and may not use it for anything else.</li>{/if}
		<li>{app.onSale ? 'Nothing is sold, and nothing is shared with anyone else, except what FastSpring needs for a purchase (see Payments). There are' : 'Nothing is sold or shared with anyone else, and there are'} no ads or trackers.</li>
		<li>Admins can see accounts, games, chat and feedback, to look after the server. New feedback may also be emailed to them, with your user name.</li>
	</ul>

	<h3>How long it is kept</h3>
	<ul>
		<li><b>Guests:</b> deleted with their lessons a week after their last action.</li>
		<li><b>Games that never start:</b> deleted after 30 days, unless Sun Barons made them for visitors to join.</li>
		<li><b>Accounts:</b> deleted after 6 months with no sign-in.</li>
		<li><b>Finished games:</b> deleted, with their chat, 90 days after they end. Until then a deleted player appears in them as "former player".</li>
	</ul>

	<h3>Removing your data</h3>
	<p>Use <b>Delete my account</b> on the <a href={resolve('/account')}>Account</a> page. It removes your account, your record, templates, sessions, announcements, messages from the admins, private maps and themes, lessons and the games you created that have not started.
		In games in play your seat is given up; in games that go on or are finished (with their descriptions), chat, feedback and public maps or themes your name is replaced by "former player".</p>
	{#if app.aws}
	<p id="data-deletion">To delete your data: sign in (with Google or Facebook too), open <b>Account</b>, press <b>Delete my account</b>, and sign in once more when asked.
		This also deletes your sign-in at Cognito. If you signed in with Google or Facebook, you can also remove Sun Barons from the apps connected to that account;
		that stops the sign-in but does not delete your Sun Barons data, so delete the account here first.</p>
	{/if}

	<p class="links"><a href={resolve('/help')}>← Help</a> · <a href={resolve('/license')}>License</a>{#if app.aws}{' · '}<a href={resolve('/terms')}>Terms of service</a>{/if}</p>
</main>
