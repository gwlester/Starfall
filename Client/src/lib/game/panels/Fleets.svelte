<script lang="ts">
	// My fleets (tap one to select it; the map marks it) and the enemy ships I can see.
	import type { Json } from '#lib/api.ts';
	import { tick, type Snippet } from 'svelte';
	import type { Game } from '../game.svelte.ts';
	import { cargoText, wayText } from '../text.ts';
	import Ships from '../Ships.svelte';
	import Emblem from '../Emblem.svelte';

	let { g, selectedExtra }: { g: Game; selectedExtra?: Snippet<[Json]> } = $props();
	const v = $derived(g.view);
	const me = $derived(v?.players.find((p: Json) => p.me));
	const seen = $derived((v?.fleets || []).filter((f: Json) => !f.mine));

	const FILTERS = [['need', 'Need orders'], ['has', 'Has orders'], ['all', 'All']] as const;
	const told = $derived(new Set(g.fleets.filter((f: Json) => g.words!.hasOrders(f, g.orders)).map((f: Json) => f.id)));
	const count = $derived({ need: g.fleets.length - told.size, has: told.size, all: g.fleets.length });
	const shown = $derived(g.fleets.filter((f: Json) => g.fitsFilter(f)));

	// A card that opens (from the list or the map) scrolls into view, whole; one taller than the list shows from its top.
	let list: HTMLElement | undefined = $state();
	$effect(() => {
		const id = g.selected;
		if (id) void tick().then(() => {
			const card = list?.querySelector<HTMLElement>('.fleet.sel'), room = list?.parentElement?.clientHeight ?? 0;
			card?.scrollIntoView({ block: card.offsetHeight + 12 > room ? 'start' : 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
		});
	});
</script>

{#if v}
	{#if !g.fleets.length}<p class="muted">You have no fleets.</p>
	{:else}
		<div class="filter" role="group" aria-label="Which fleets to list">
			{#each FILTERS as [id, label] (id)}<button class={{ on: g.fleetFilter === id }} aria-pressed={g.fleetFilter === id} data-filter={id} onclick={() => (g.fleetFilter = id)}>{label} ({count[id]})</button>{/each}
		</div>
		{#if !shown.length}<p class="muted">{g.fleetFilter === 'need' ? 'Every fleet has its orders.' : 'No fleet has orders yet.'}</p>{/if}
	{/if}
	<div bind:this={list}>
	{#each shown as f (f.id)}
		<div class={["fleet", { sel: g.selected === f.id }]} data-fleet-row={f.id}>
			<button class="row" onclick={() => g.selectFleet(g.selected === f.id ? null : f.id)} aria-pressed={g.selected === f.id}>
				<Emblem race={me?.human ? 'human' : me?.race} color={g.colorOf(f.owner)} />
				<span>{g.words!.fleetStatus(f)}{#if f.phantom} <span class="plan" data-phantom>illusion</span>{/if}{#if f.damage}{' '}<span class="hurt" data-hurt>{Object.values(f.damage as Record<string, Json[]>).flat().length} damaged</span>{/if}{#if f.cloak === 'on'} <span class="plan" data-cloaked>cloaked</span>{/if}{#if f.signals && f.signals !== 'as_is'} <span class="plan" data-signals>{f.signals === 'stronger' ? 'looks twice as big' : 'looks half as big'}</span>{/if}<br /><span class="muted"><Ships ships={f.ships} loads={f.loads} color={g.colorOf(f.owner)} /></span>
					{#if g.selected !== f.id}{#each g.words!.fleetPlan(f, g.orders) as what (what)}<span class="plan" data-plan>{what}</span>{' '}{/each}{/if}</span>
			</button>
			{#if g.selected === f.id}{@render selectedExtra?.(f)}{/if}
		</div>
	{/each}
	</div>
	<h3>Enemy ships seen ({seen.length})</h3>
	{#each seen as f, i (f.id ?? i)}
		<div class="muted"><Emblem race={v.players.find((p: Json) => p.id === f.owner)?.race} color={f.unknown ? '#888' : g.colorOf(f.owner)} size={13} />
			{f.unknown ? 'Unknown owner' : g.words!.sideName(f.owner)} at {f.at ? `'${f.at}'` : g.words!.placeOf(f)}: <Ships ships={f.ships} dim={f.dim} color={g.colorOf(f.owner)} />{#if f.cargo}{' '}<span data-cargo>(aboard: {cargoText(f.cargo) || 'nothing'})</span>{/if}{#if wayText(f)}{' '}<span data-bound>({wayText(f)})</span>{/if}</div>
	{:else}<p class="muted">None</p>{/each}
{/if}

<style>
	.fleet { border: 1px solid var(--border); border-radius: 6px; margin: 4px 0; scroll-margin: 6px; }
	.fleet.sel { border-color: var(--accent); }
	.row { display: flex; flex-wrap: nowrap; gap: 8px; align-items: flex-start; width: 100%; text-align: left; background: none; border: 0; color: var(--text); padding: 6px 8px; font: inherit; }
	.row > :global(*:last-child) { flex: 1; min-width: 0; }
	.filter { display: flex; gap: 4px; margin-bottom: 6px; }
	.filter button { flex: 1; padding: 4px 6px; font-size: 0.88em; white-space: nowrap; background: none; color: var(--muted); border: 1px solid var(--border); }
	.filter button.on { color: var(--text); border-color: var(--accent); }
	.hurt { color: var(--err); margin-left: 6px; font-size: 0.93em; }
	.plan { color: var(--ok); margin-left: 6px; font-size: 0.93em; }
	h3 { margin: 12px 0 4px; }
</style>
