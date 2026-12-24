<script lang="ts">
	// The game's chat: one channel for everyone plus private messages to players I have met (R28-3 to R28-6).
	import { onDestroy, onMount, tick } from 'svelte';
	import type { Json } from '#lib/api.ts';
	import { errorText } from '#lib/api.ts';
	import type { Game } from '../game.svelte.ts';

	let { g }: { g: Game } = $props();
	const C = $derived(g.chat);
	let text = $state(''), to = $state(''), err = $state(''), log: HTMLDivElement | undefined = $state();
	onMount(() => {
		g.chatOpen = true;
		g.loadChat();
	});
	onDestroy(() => (g.chatOpen = false));

	// stay at the bottom unless the player scrolled back to read
	let atEnd = true;
	$effect.pre(() => {
		void C;
		if (log) atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 30;
	});
	$effect(() => {
		void C;
		if (log && atEnd) tick().then(() => log && (log.scrollTop = log.scrollHeight));
	});

	async function send() {
		const t = text.trim();
		if (!t) return;
		const r = await g.call('chat_post', { text: t, to: to || null });
		if (r.ok) {
			text = '';
			err = '';
			atEnd = true;
			await g.loadChat();
		} else err = errorText(r);
	}
	async function mute(player: string, on: boolean) {
		await g.call('chat_mute', { player, on });
		await g.loadChat();
	}
	async function remove(id: number) {
		if (!confirm('Remove this comment for everyone?')) return;
		await g.call('chat_delete', { id });
		await g.loadChat();
	}
	function key(e: KeyboardEvent) {
		if (e.key === 'Enter' && !e.shiftKey) {
			e.preventDefault();
			send();
		}
	}
</script>

{#if !C}<p class="muted">Loading the chat…</p>{:else}
	<div class="log" bind:this={log} aria-live="polite">
		{#each C.messages as m (m.id)}
			{#if m.kind === 'event'}
				<div class="cm ev">Turn {m.turn} · {m.text}</div>
			{:else}
				<div class={['cm', { priv: m.to }]} data-msg={m.id}>
					<span class="muted">Turn {m.turn}</span> <b style="color:{m.from.color}">{m.from.name}</b>{#if m.to}{" "}→ <b style="color:{m.to.color}">{m.to.name}</b> <span class="muted">(private)</span>{/if}:
					{#if m.deleted}<span class="muted">(comment removed)</span>{:else}{m.text}{/if}
					{#if !m.from.me && !m.deleted}<button class="tool" title="Hide their comments (only for you)" onclick={() => mute(m.from.id, true)}>mute</button>{/if}
					{#if C.can_moderate && !m.deleted}<button class="tool" title="Remove this comment for everyone" onclick={() => remove(m.id)}>remove</button>{/if}
				</div>
			{/if}
		{:else}<p class="muted">No messages yet.</p>{/each}
	</div>
	{#if C.can_post}
		<div class="row">To <select bind:value={to} aria-label="Send to">
			<option value="">everyone</option>
			{#each C.private_to as p (p.id)}<option value={p.id}>{p.name} (private)</option>{/each}
		</select> <span class="muted">{text.length ? `${text.length}/${C.max || 500}` : ''}</span></div>
		<textarea rows="2" maxlength={C.max || 500} bind:value={text} onkeydown={key} aria-label="Message" placeholder="Say something (plain text)"></textarea>
		<div class="row"><button onclick={send}>Send</button> {#if err}<span class="err" role="alert">{err}</span>{/if}</div>
	{:else}<p class="muted">You can read the chat but no longer post.</p>{/if}
	{#if C.muted.length}
		<p class="muted">Muted: {#each C.muted as p (p)}{g.words?.sideName(p)} <button class="tool" onclick={() => mute(p, false)}>unmute</button> {/each}</p>
	{/if}
{/if}

<style>
	.log { max-height: min(50vh, 420px); overflow-y: auto; border: 1px solid var(--border); border-radius: 6px; padding: 4px 6px; margin-bottom: 6px; }
	.cm { margin: 3px 0; overflow-wrap: anywhere; white-space: pre-wrap; }
	.cm.ev { color: var(--muted); font-style: italic; }
	.cm.priv { background: color-mix(in srgb, var(--accent) 10%, transparent); border-radius: 4px; }
	.tool { padding: 0 5px; font-size: 0.8em; margin-left: 4px; }
	textarea { width: 100%; box-sizing: border-box; font: inherit; }
	.row { display: flex; gap: 6px; align-items: center; margin: 4px 0; }
</style>
