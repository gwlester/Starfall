<script lang="ts">
	// Privacy (R44-6): what this server keeps, for how long, and how to remove it. Anyone may read it.
	import { resolve } from '$app/paths';
</script>

<svelte:head><title>Privacy · Starfall</title></svelte:head>

<main class="reading prose">
	<h2>Privacy</h2>
	<p class="muted">This page describes this Starfall server. Last changed 23 December 2026.</p>

	<h3>What is kept</h3>
	<ul>
		<li><b>Your account:</b> user name, display name, email address, roles, when it was made and when you last signed in.</li>
		<li><b>Sign-in:</b> your password only as a salted hash (it cannot be read back); for a passkey only its public key and the name you gave it.
			A sign-in leaves a random token in your browser's storage. There are no cookies.</li>
		<li><b>Your play:</b> the games you are in, your orders, chat messages, feedback you send, and announcements for you.</li>
		<li><b>Your creations:</b> star maps and themes you save.</li>
		<li><b>The server log:</b> each request (what was asked, when, by which user name). It does not record your address and is emptied each time the server starts.
			When you try the tutorial as a guest, your address is held in memory for an hour, to limit how many guests one place can make.</li>
	</ul>

	<h3>What it is used for</h3>
	<ul>
		<li>Running the games and showing you what you are allowed to see. Your email is visible only to the server's admins; no email is sent from this server.</li>
		<li>Nothing is sold or shared with anyone else, and there are no ads or trackers.</li>
		<li>Admins can see accounts, games, chat and feedback, to look after the server.</li>
	</ul>

	<h3>How long it is kept</h3>
	<ul>
		<li><b>Guests:</b> deleted with their lessons a week after their last action.</li>
		<li><b>Games that never start:</b> deleted after 30 days.</li>
		<li><b>Accounts:</b> deleted after 6 months with no sign-in.</li>
		<li><b>Finished games:</b> deleted, with their chat, 90 days after they end. Until then a deleted player appears in them as "former player".</li>
	</ul>

	<h3>Removing your data</h3>
	<p>Use <b>Delete my account</b> on the <a href={resolve('/account')}>Account</a> page. It removes your account, sessions, announcements, private maps and themes, lessons and the games you created that have not started.
		In games in play your seat is given up; in finished games, chat, feedback and public maps or themes your name is replaced by "former player".</p>

	<p><a href={resolve('/help')}>← Help</a> · <a href={resolve('/license')}>License</a></p>
</main>

<style>
	.prose li { margin: 4px 0; }
	h3 { margin-top: 1.2em; }
</style>
