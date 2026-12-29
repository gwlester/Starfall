<script lang="ts">
	// The optional rules of a game: when it is made, and until another player joins. `O`: what /api/options tells.
	import { resolve } from '$app/paths';
	import type { Json } from '#lib/api.ts';

	let { O, rules = $bindable(), sharing = $bindable() }: { O: Json; rules: string[]; sharing: boolean } = $props();
	const subRules = (parent: string) => (O.optional_rules || []).filter((r: Json) => r.parent === parent);
	function toggleRule(id: string, on: boolean) {
		rules = on ? [...rules, id] : rules.filter((x) => x !== id && !subRules(id).some((s: Json) => s.id === x));
	}
</script>

<fieldset class="group">
	<legend>Optional rules</legend>
	<p class="muted hint">C, D and E are about late technologies: they need 44 turns or more. So do the higher levels of I, and J, K, L, P, Q, R, S and T are at their best in games of 60 turns or more. <a href={resolve('/help') + '#help-length'} target="_blank" rel="noopener">Which rules suit a long game?</a></p>
	<div class="rules">
	<label class="blk" title="What any colony pays for a technology counts for your whole empire. Without this rule each colony pays for its own, and the first to pay in full gives it to all."><input type="checkbox" bind:checked={sharing} /> Colonies share research</label>
	{#each O.optional_rules.filter((r: Json) => r.id !== 'H_victory' && (!r.parent || r.parent === 'H_victory')) as r (r.id)}
		<label class="blk" title={r.summary}><input type="checkbox" checked={rules.includes(r.id)} onchange={(e) => toggleRule(r.id, e.currentTarget.checked)} /> {r.name || r.id}</label>
		{#each subRules(r.id) as sr (sr.id)}
			<label class="blk sub" title={sr.summary}><input type="checkbox" checked={rules.includes(sr.id)} disabled={!rules.includes(r.id)} onchange={(e) => toggleRule(sr.id, e.currentTarget.checked)} /> ↳ {sr.name || sr.id}</label>
		{/each}
		{#if r.id === 'G_racial_advantages'}
			<div class="muted sub">{#each Object.entries(O.advantages) as [k, t] (k)}<div><b>{(O.sides.find((s: Json) => s.id === k) || {}).name || k}:</b> {t}</div>{/each}<div>Humans have no advantage.</div></div>
		{/if}
	{/each}
	</div>
</fieldset>

<style>
	.blk { display: block; color: var(--text); }
	.sub { margin-left: 22px; }
	.group { margin: 4px 0; padding: 6px 12px 10px; border: 1px solid var(--border); border-radius: 8px; }
	.rules { columns: 28rem; column-gap: 28px; }
	.rules > * { break-inside: avoid; }
	.rules > .sub { break-before: avoid; }
	.group legend { padding: 0 6px; color: var(--muted); }
</style>
