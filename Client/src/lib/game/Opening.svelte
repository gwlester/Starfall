<script lang="ts">
	// The opening purchase: bonus EDP before turn 1 for scouts, corvettes and level 1 research.
	import { untrack } from 'svelte';
	import type { Json } from '#lib/api.ts';
	import { errorText } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';
	import { nice } from './text.ts';
	import Pic from './Pic.svelte';
	import { most, openingCost, typed } from './production.ts';

	let { g }: { g: Game } = $props();
	const v = untrack(() => g.view);
	const ip = v.opening.ip;
	const lvl1 = (Object.values(v.research.tracks).flat() as Json[]).filter((t) => t.level === 1 && t.status !== 'owned');
	let scouts = $state(0), corvettes = $state(0), err = $state(''), busy = $state(false);
	const research: Record<string, number> = $state({});
	const total = $derived(openingCost(scouts || 0, corvettes || 0, research));

	// each box goes as far as the EDP left by the others
	const mostScouts = $derived(most(ip, ip, (n) => openingCost(n, corvettes, research))), mostCorvettes = $derived(most(ip, ip, (n) => openingCost(scouts, n, research)));
	const mostResearch = (t: Json) => most(ip, t.cost, (n) => openingCost(scouts, corvettes, { ...research, [t.id]: n }));

	async function buy() {
		busy = true;
		const r = await g.call('opening', { buy: { scouts: scouts || 0, corvettes: corvettes || 0, research: Object.fromEntries(Object.entries(research).filter(([, n]) => n > 0)) } });
		busy = false;
		if (!r.ok) {
			err = errorText(r);
			return;
		}
		await g.load();
		g.say(g.view?.phase === 'opening' ? "Purchase made. Waiting for the other players' purchases." : 'Purchase made. Turn 1 begins.');
	}
</script>

<div class="overlay">
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="opTitle">
		<h2 id="opTitle">Opening purchase</h2>
		<p class="muted">Before turn 1 you have {ip} EDP (Excess Domestic Product) to spend on scouts (3 each, 5 a pair), corvettes (8) and level 1 research. Unspent EDP is lost.</p>
		<div class="row"><label><Pic ship="scout" color={g.colorOf(v.me.id)} /> Scouts <input type="number" min="0" max={mostScouts} value={scouts} oninput={(e) => (scouts = typed(e, mostScouts))} /></label></div>
		<div class="row"><label><Pic ship="corvette" color={g.colorOf(v.me.id)} /> Corvettes <input type="number" min="0" max={mostCorvettes} value={corvettes} oninput={(e) => (corvettes = typed(e, mostCorvettes))} /></label></div>
		{#each lvl1 as t (t.id)}
			<div class="row"><label>{nice(t.id)} <input type="number" min="0" max={mostResearch(t)} value={research[t.id] || 0} oninput={(e) => (research[t.id] = typed(e, mostResearch(t)))} /></label>
				<span class="muted">of {t.cost} EDP{t.effect ? ' · ' + t.effect : ''}</span></div>
		{/each}
		<p><b class={total > ip ? 'err' : ''} data-testid="opening-total">Spending {total} of {ip} EDP</b></p>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		<button class="primary" disabled={busy || total > ip} onclick={buy}>Buy</button>
	</div>
</div>

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(620px, 96vw); max-height: 92vh; overflow: auto; }
	h2 { margin: 0 0 6px; font-size: 1.1em; }
	.row { margin: 5px 0; }
	input[type='number'] { width: 5em; }
</style>
