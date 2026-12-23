<script lang="ts">
	// Tell the makers about a bug, an idea or a rule question; the player, turn and open star go with it.
	import { errorText } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';

	let { g, onclose }: { g: Game; onclose: () => void } = $props();
	let kind = $state('other'), text = $state(''), err = $state(''), busy = $state(false);
	async function send() {
		busy = true;
		const r = await g.call('feedback', { kind, text, context: g.starSel ? 'star ' + g.starSel : '' });
		busy = false;
		if (r.ok) {
			g.say('Thank you - your feedback was sent.');
			onclose();
		} else err = errorText(r);
	}
</script>

<div class="overlay" role="presentation" onclick={(e) => e.target === e.currentTarget && onclose()}>
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="fbTitle">
		<h2 id="fbTitle">Feedback</h2>
		<label>About <select bind:value={kind}><option value="bug">a bug</option><option value="idea">an idea</option><option value="rules">the rules</option><option value="other">something else</option></select></label>
		<textarea rows="7" maxlength="4000" bind:value={text} aria-label="Your feedback" placeholder="What happened, or what would you like?"></textarea>
		<p class="muted">Your player, the turn{g.starSel ? ' and the star you have open' : ''} are sent with it.</p>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		<button class="primary" disabled={busy} onclick={send}>Send</button> <button onclick={onclose}>Cancel</button>
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(560px, 96vw); }
	h2 { margin: 0 0 8px; font-size: 1.1em; }
	textarea { width: 100%; box-sizing: border-box; font: inherit; margin-top: 8px; }
</style>
