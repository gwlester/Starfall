<script lang="ts">
	// Admin: write to one user (a message or a warning), or answer their feedback.
	import { api, errorText, type Json } from '#lib/api.ts';

	let { to, feedback, onclose, onsent }: { to: string; feedback?: Json; onclose: () => void; onsent: () => void } = $props();
	let warning = $state(false), done = $state(false), text = $state(''), err = $state(''), busy = $state(false);
	async function send() {
		busy = true;
		try {
			const r = await api('/api/admin/messages', { to, text, feedback: feedback?.id, done, kind: feedback ? 'reply' : warning ? 'warning' : 'message' });
			if (r.ok) onsent();
			else err = errorText(r);
		} catch (e) {
			err = (e as Error).message;
		}
		busy = false;
	}
</script>

<div class="overlay" role="presentation">
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="msgTitle">
		<h2 id="msgTitle">{feedback ? 'Reply to' : 'Message'} {to}</h2>
		{#if feedback}<blockquote>{feedback.text}</blockquote>{/if}
		<textarea rows="6" maxlength="2000" bind:value={text} aria-label="Your message"></textarea>
		<p class="muted">They see it at the top of every page until they press "Got it", from "the Sun Barons admins" (not your name).</p>
		{#if feedback}<label><input type="checkbox" bind:checked={done} /> also mark the feedback done</label>
		{:else}<label><input type="checkbox" bind:checked={warning} /> this is a warning about conduct</label>{/if}
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		<p><button class="primary" disabled={busy} onclick={send}>Send</button> <button onclick={onclose}>Cancel</button></p>
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(560px, 96vw); }
	h2 { margin: 0 0 8px; font-size: 1.1em; }
	blockquote { margin: 0 0 8px; padding-left: 10px; border-left: 3px solid var(--border); color: var(--muted); white-space: pre-wrap; max-height: 8em; overflow: auto; }
	textarea { width: 100%; box-sizing: border-box; font: inherit; }
</style>
