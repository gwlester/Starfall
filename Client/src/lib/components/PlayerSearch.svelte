<script module lang="ts">
	export type Player = { name: string; display: string };
	export const playerLabel = (p: Player) => (p.display.toLowerCase() === p.name ? p.display : `${p.display} (${p.name})`);
</script>

<script lang="ts">
	// Find players in a window: search by the beginning of a name, pick one (`one`) or several.
	import { tick } from 'svelte';
	import { api, errorText } from '#lib/api.ts';

	let { one = false, chosen = [], most = 30, label = 'Find players', onpick }: { one?: boolean; chosen?: Player[]; most?: number; label?: string; onpick: (p: Player[]) => void } = $props();
	let dlg: HTMLDialogElement | undefined = $state();
	let open = $state(false), text = $state(''), found = $state<Player[]>([]), more = $state(false), looked = $state(''), err = $state(''), picked = $state<Player[]>([]);
	let timer: ReturnType<typeof setTimeout> | undefined;
	const typed = $derived(text.trim().toLowerCase());
	const has = (list: Player[], name: string) => list.some((x) => x.name === name);
	const room = $derived(most - chosen.length - picked.length);
	async function show() {
		text = looked = err = '';
		found = picked = [];
		open = true;
		await tick();
		dlg?.showModal();
	}
	async function look() {
		clearTimeout(timer);
		const asked = typed;
		if (asked.length < 3) return;
		try {
			const r = await api('/api/players?q=' + encodeURIComponent(asked), undefined, { background: true });
			if (asked !== typed) return;                                       // more has been typed since
			err = r.error ? errorText(r) : '';
			found = r.players || [];
			more = !!r.more;
			looked = asked;
		} catch (e) {
			err = (e as Error).message;
		}
	}
	function typing() {
		clearTimeout(timer);
		timer = setTimeout(look, 300);
	}
	function pick(p: Player) {
		if (one) { onpick([p]); dlg?.close(); return; }
		picked = has(picked, p.name) ? picked.filter((x) => x.name !== p.name) : [...picked, p];
	}
	function done() {
		onpick(picked);
		dlg?.close();
	}
</script>

<button type="button" class="glass" title={label} aria-label={label} onclick={show}>🔍</button>
{#if open}
	<dialog bind:this={dlg} onclose={() => (open = false)} aria-label={label}>
		<h2>{label}</h2>
		<form onsubmit={(e) => { e.preventDefault(); look(); }}>
			<input type="search" autocomplete="off" aria-label="Player's name" placeholder="3 letters or more of a name" bind:value={text} oninput={typing} />
			<button disabled={typed.length < 3}>Search</button>
		</form>
		<div class="found" role="status">
			{#if err}<p class="err">{err}</p>
			{:else if typed.length < 3}<p class="muted">Searches user names and display names by their beginning.</p>
			{:else if looked === typed}
				{#each found as p (p.name)}
					{#if one}<button type="button" class="hit" onclick={() => pick(p)}>{playerLabel(p)}</button>
					{:else}<label class="hit"><input type="checkbox" checked={has(picked, p.name) || has(chosen, p.name)} disabled={has(chosen, p.name) || (room < 1 && !has(picked, p.name))} onchange={() => pick(p)} /> {playerLabel(p)}{has(chosen, p.name) ? ' · already on the list' : ''}</label>{/if}
				{/each}
				{#if more}<p class="muted">There are more: type more letters.</p>{/if}
				{#if !found.length}<p class="muted">Nobody found. Some players choose not to be found; if you know the exact user name, you can still invite them.</p>
					{#if /^[a-z][a-z0-9_.-]{2,23}$/.test(typed)}<button type="button" class="hit" onclick={() => { pick({ name: typed, display: typed }); if (!one) text = ''; }}>Use the user name {typed}</button>{/if}{/if}
			{/if}
		</div>
		{#if picked.length}<p data-testid="picked">Picked: {picked.map(playerLabel).join(', ')}</p>{/if}
		<p>{#if !one}<button type="button" class="primary" disabled={!picked.length} onclick={done}>Add {picked.length || ''} to the list</button>{/if}
			<button type="button" onclick={() => dlg?.close()}>Cancel</button></p>
	</dialog>
{/if}

<style>
	dialog { width: min(480px, 96vw); max-height: 90vh; box-sizing: border-box; background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }
	dialog::backdrop { background: rgb(0 0 0 / 0.6); }
	h2 { margin: 0 0 8px; }
	form { display: flex; gap: 6px; }
	form input { flex: 1; min-width: 0; }
	.found { min-height: 12em; max-height: 50vh; overflow: auto; margin: 8px 0; }
	.hit { display: block; width: 100%; box-sizing: border-box; text-align: left; padding: 8px 6px; margin: 2px 0; }
	p { margin: 6px 0; }
</style>
