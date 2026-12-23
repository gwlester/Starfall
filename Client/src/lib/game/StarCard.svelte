<script lang="ts">
	// What I know about one star: its planets and colonies, and the ships I can see there.
	import type { Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import type { Snippet } from 'svelte';
	import type { Game } from './game.svelte.ts';
	import { coord, planetText, shipsText } from './text.ts';

	let { g, name, planetExtra }: { g: Game; name: string; planetExtra?: Snippet<[Json, Json]> } = $props();
	const v = $derived(g.view);
	const st = $derived(g.star(name));
	const sys = $derived(g.systems.get(name));
	const col = $derived((app.art as Json).starColors[st?.color] || '#fff');
	const here = $derived((v?.fleets || []).filter((f: Json) => f.at === name));
	const cap = $derived(v?.me.capital);
	const mineAt = (i: number) => (v?.colonies || []).find((c: Json) => c.star === name && c.planet === i);
	function colonyText(p: Json): string {
		const c = p.colony, mine = c.owner === v.me.id;
		const who = mine ? (cap && !cap.carrier && cap.star === name && cap.planet === p.index ? '★ Your capital' : 'Your colony') : g.words!.sideName(c.owner) + ' colony';
		return who + (c.population != null ? ', ' + c.population + ' million' : '') + (c.shield ? ', shielded' : '') + (c.factories ? ', ' + c.factories + ' factories' : '');
	}
</script>

{#if st && v}
	<section class="sc" style="border-color:{col}" data-card={name}>
		<header style="background:{col}22">
			<b style="color:{col}">{name}</b> <span class="muted">{st.color} star · {coord(st.pos)}</span>
			<button class="x" aria-label="Close" onclick={() => g.openStar(null)}>✕</button>
		</header>
		<div class="body">
			{#if v.guards && v.guards.star === name && v.guards.state === 'standing'}
				<p class="err">Guarded by 5 neutral dreadnoughts (they fight anyone who arrives).</p>
			{/if}
			{#if !sys}
				<p class="muted">Not explored yet. Send ships here to find out what is there.</p>
			{:else if !sys.planets.length}
				<p class="muted">No planets.</p>
			{:else}
				{#each sys.planets as p (p.index)}
					<div class="planet">
						<b>Planet {p.index + 1}</b>: {planetText(p)}
						{#if p.colony}<br /><span class="ok">{colonyText(p)}</span>{/if}
						{#if mineAt(p.index)}
							<br /><span class={g.words!.prodTag(mineAt(p.index)).due ? 'due' : 'muted'}>{g.words!.prodTag(mineAt(p.index)).text}</span>
							{@render planetExtra?.(p, mineAt(p.index))}
						{/if}
					</div>
				{/each}
			{/if}
			{#if here.length}
				<p class="muted">Ships here: {here.map((f: Json) => (f.mine ? `'${f.name}'` : g.words!.sideName(f.owner) + ' ' + shipsText(f.ships))).join('; ')}</p>
			{/if}
		</div>
	</section>
{/if}

<style>
	.sc { border: 1px solid; border-radius: 8px; font-size: 0.93em; }
	header { padding: 6px 34px 6px 10px; border-radius: 8px 8px 0 0; position: relative; }
	.x { position: absolute; right: 4px; top: 3px; padding: 2px 7px; background: none; border: 0; color: var(--muted); }
	.body { padding: 4px 10px 8px; }
	.planet { margin: 4px 0; }
	p { margin: 4px 0; }
	.due { color: var(--accent); font-weight: 600; }
</style>
