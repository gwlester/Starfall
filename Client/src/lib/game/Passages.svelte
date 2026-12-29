<script lang="ts">
	// The wormholes, gates and ruins at one place, and a button to send the selected fleet through.
	import type { Game } from './game.svelte.ts';
	import type { Pt } from './geo.ts';
	import { RUIN, endText, sameJump, ways, type Way } from './passages.ts';

	let { g, star = null, pos }: { g: Game; star?: string | null; pos: Pt } = $props();
	const o = $derived(g.orders), v = $derived(g.view);
	const here = $derived(ways(v, (n) => g.star(n).pos).filter((w) => w.near.pos[0] === pos[0] && w.near.pos[1] === pos[1] || (star && w.near.star === star)));
	const ruin = $derived(star ? v?.passages?.ruins[star] : null);
	const wormholes = $derived(here.filter((w) => w.jump.way !== 'gate')), gates = $derived(here.filter((w) => w.jump.way === 'gate'));
	const mine = $derived((v?.passages?.gates || []).find((x: { star: string }) => x.star === star));
	const fleet = $derived(g.selected && !v?.me.left && v?.phase !== 'finished' ? g.words?.fleetOf(g.selected) : null);
	let bad = $state(''), to = $state('');
	const gate = $derived(gates.find((w) => w.key === to) ?? gates[0]);
	const send = (w: Way) => g.setOut(fleet.id, async (fid) => {
		const called = fleet.name;
		bad = (await o.jump(fid, w.jump)) || '';
		if (!bad) g.say(`Fleet '${called}' goes through ${w.name === 'gate' ? 'the gate' : w.name}.`);
	});
</script>

{#snippet through(w: Way)}
	{#if fleet}
		{#if sameJump(o.jumps[fleet.id], w.jump)}<span class="ok">Fleet '{fleet.name}' goes through.</span>
		{:else}<button class="small" data-through={w.key} onclick={() => send(w)}>Send '{fleet.name}' through</button>{/if}
	{/if}
{/snippet}

{#if ruin}<div data-ruins>Ruins of vanished builders: {RUIN[ruin] ?? ruin}.{#if ruin === 'gate' && !mine}{' '}<span class="muted">You need Wormhole theory to use it.</span>{/if}</div>{/if}
{#each wormholes as w (w.key)}
	<div data-wormhole={w.key}><b>{w.name[0].toUpperCase() + w.name.slice(1)}</b>: {w.far ? `leads to ${endText(w.far)}` : 'nobody of yours knows where it leads; a survey ship can find out'}.
		<span class="muted" data-steady>{w.loose === null ? 'You cannot tell whether it is stable.' : w.loose ? 'It is unstable: one of its ends does not stay in place.' : 'It is stable.'}</span>
		{#if w.closed}<span class="err">Closed until turn {w.closed}.</span>{/if}
		{@render through(w)}</div>
{/each}
{#if mine}
	<div data-gate><b>Jump gate</b>{mine.closed ? `, closed until turn ${mine.closed}` : ''}.
		{#if gates.length}
			<label>To <select value={gate.key} onchange={(e) => (to = e.currentTarget.value)} aria-label="Gate to come out of">{#each gates as w (w.key)}<option value={w.key}>{w.jump.to}</option>{/each}</select></label>
			{@render through(gate)}
		{:else}<span class="muted">You need a second gate to go to.</span>{/if}
	</div>
{/if}
{#if bad}<div class="err" role="alert">{bad}</div>{/if}

<style>
	div { margin: 4px 0; }
	.small { padding: 2px 8px; font-size: 0.88em; }
</style>
