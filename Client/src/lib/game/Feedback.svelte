<script lang="ts">
	// Tell the makers about a bug, an idea or a rule question. From a game (`g`) the player, turn and open star go
	// with it; from any other page (the header's link) the page does.
	import { page } from '$app/state';
	import { api, errorText } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';

	let { g, onclose }: { g?: Game; onclose: () => void } = $props();
	const where = page.url.pathname;
	let kind = $state('other'), text = $state(''), err = $state(''), busy = $state(false), sent = $state(false);
	async function send() {
		busy = true;
		const r = g ? await g.call('feedback', { kind, text, context: g.starSel ? 'star ' + g.starSel : '' })
			: await api('/api/feedback', { kind, text, context: 'page ' + where });
		busy = false;
		if (r.ok) {
			if (!g) return void (sent = true);
			g.say('Thank you - your feedback was sent.');
			onclose();
		} else err = errorText(r);
	}
</script>

<div class="overlay" role="presentation" onclick={(e) => e.target === e.currentTarget && onclose()}>
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="fbTitle">
		<h2 id="fbTitle">Feedback</h2>
		{#if sent}
		<p class="ok" role="status">Thank you - your feedback was sent.</p>
		<button class="primary" onclick={onclose}>Close</button>
		{:else}
		<label>About <select bind:value={kind}><option value="bug">a bug</option><option value="idea">an idea</option><option value="rules">the rules</option><option value="other">something else</option></select></label>
		<textarea rows="7" maxlength="4000" bind:value={text} aria-label="Your feedback" placeholder="What happened, or what would you like?"></textarea>
		<p class="muted">{#if g}Your player, the turn{g.starSel ? ' and the star you have open' : ''} are sent with it.{:else}Your user name and the page you are on are sent with it.{/if}</p>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		<button class="primary" disabled={busy} onclick={send}>Send</button> <button onclick={onclose}>Cancel</button>
		{/if}
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(560px, 96vw); }
	h2 { margin: 0 0 8px; font-size: 1.1em; }
	textarea { width: 100%; box-sizing: border-box; font: inherit; margin-top: 8px; }
</style>
