<script lang="ts">
	// What I know about one star: its planets and colonies, and the ships I can see there.
	import type { Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import type { Snippet } from 'svelte';
	import type { Game } from './game.svelte.ts';
	import { SPECIES, asOf, basesText, cargoText, wayText, coord, devices, marketText, plagueText, planetText, plural, stationed, damageLines, worksText } from './text.ts';
	import Pic from './Pic.svelte';
	import Passages from './Passages.svelte';
	import Ships from './Ships.svelte';
	import Standing from './Standing.svelte';

	let { g, name, planetExtra }: { g: Game; name: string; planetExtra?: Snippet<[Json, Json]> } = $props();
	const o = $derived(g.orders);
	// "Send here" for the selected fleet (tap a fleet, then a star)
	const fleet = $derived(g.selected ? g.words?.fleetOf(g.selected) : null);
	const sendable = $derived(!!fleet && !g.view?.me.left && g.view?.phase !== 'finished' && !(fleet.at === name && !fleet.destination && !(fleet.id in o.moves) && !o.jumps[fleet.id] && !o.lines[fleet.id]));
	const already = $derived(!!fleet && !o.jumps[fleet.id] && !o.lines[fleet.id] && (fleet.id in o.moves ? o.moves[fleet.id] === name : fleet.destination === name && !fleet.jump));
	let sendErr = $state('');
	const send = () => g.setOut(fleet.id, async (fid) => {
		const to = name, called = fleet.name;
		sendErr = (await o.moveTo(fid, to)) || '';
		if (!sendErr) g.say(`Fleet '${called}' is going to '${to}'.`);
	});
	// what my warships here can kill this turn (rule 4.4.10: corvette 1, cruiser 3, dreadnought 5 million)
	const RATE: Record<string, number> = { corvette: 1, cruiser: 3, dreadnought: 5, patrol_boat: 1, gunboat: 3, monitor: 5 };
	const ravageLimit = $derived(g.mine.filter((f: Json) => f.at === name).reduce((a: number, f: Json) => a + Object.entries(f.ships).reduce((b, [t, n]) => b + (RATE[t] || 0) * (n as number), 0), 0));
	const counts: Record<string, number> = $state({});
	const val = (k: string, planned: number) => counts[k] ?? planned;
	const v = $derived(g.view);
	const st = $derived(g.star(name));
	const sys = $derived(g.systems.get(name));
	const col = $derived((app.art as Json).starColors[st?.color] || '#fff');
	const here = $derived((v?.fleets || []).filter((f: Json) => f.at === name && !(f.mine && stationed(f))));
	/** Patrol boats, gunboats and monitors of mine: they are in no list of fleets, so all there is to do with them is here. */
	const posts = $derived(g.mine.filter((f: Json) => f.at === name && stationed(f)));
	const canOrder = $derived(!v?.me.left && v?.phase !== 'finished');
	const cap = $derived(v?.me.capital);
	const mineAt = (i: number) => (v?.colonies || []).find((c: Json) => c.star === name && c.planet === i);
	/** An illusion of mine that makes an empty planet look like a colony. */
	const ghostAt = (i: number) => ((v?.foresight?.illusions?.colonies ?? []) as Json[]).find((x) => x.star === name && x.planet === i);
	/** The plagues I hold that were made for whoever lives there. */
	const plaguesFor = (p: Json): Json[] => {
		const who = p.colony && (v?.players || []).find((x: Json) => x.id === p.colony.owner);
		return who?.met && !who.me ? (v?.plagues?.hand || []).filter((h: Json) => h.against === (who.race && SPECIES[who.race] ? who.race : 'human')) : [];
	};
	function colonyText(p: Json): string {
		const c = p.colony, mine = c.owner === v.me.id;
		const who = mine ? (cap && !cap.carrier && cap.star === name && cap.planet === p.index ? '★ Your capital' : 'Your colony') : g.words!.sideName(c.owner) + ' colony';
		return who + (c.population != null ? ', ' + c.population + ' million' : '') + (c.shield ? ', shielded' : '') + (c.factories ? ', ' + c.factories + ' factories' : '') + (mine ? '' : basesText(c)) + devices(c);
	}
</script>

{#snippet held(idx: number, m: Json)}
	<!-- a colony I hold as conqueror: my warships here may kill its people or destroy its factories (rule 4.4.10) -->
	{@render countBox('ravage', idx, `Ravage: kill`, 'million', Math.min(ravageLimit, m.population), ravageLimit
		? `your warships here can kill ${ravageLimit} million a turn` : '', !ravageLimit)}
	{#if m.factories || o.wreck[name + '#' + idx]}{@render countBox('wreck', idx, 'Destroy', `of its ${m.factories} factories`, m.factories, 'at the end of the turn', false)}{/if}
	{#if m.swarm || o.cut[name + '#' + idx]}{@render countBox('cut', idx, 'Cut down', `of the ${m.swarm} parts of its swarm`, m.swarm, 'at the end of the turn', false)}{/if}
	{#if m.assimilated_in != null || v?.me.techs?.includes('assimilation')}
		<div class="count" data-assimilate>
			{#if m.assimilated_in != null}<span class="ok">Being won over: {plural(m.assimilated_in, 'more turn')}.</span>{/if}
			<label><input type="checkbox" checked={o.assim[name + '#' + idx] ?? m.assimilated_in != null} onchange={(e) => o.setAssim(name + '#' + idx, e.currentTarget.checked, m.assimilated_in != null)} /> Win over its people</label>
			<span class="muted">(12 turns without its EDP; an enemy warship here starts them again)</span>
		</div>
	{/if}
{/snippet}

{#snippet countBox(kind: 'ravage' | 'wreck' | 'cut', idx: number, before: string, after: string, max: number, note: string, none: boolean)}
	{#if none}
		<div class="muted">Your warships here could kill its people (ravage); none are here now.</div>
	{:else}
		<div class="count">
			{before} <input type="number" min="0" {max} style="width:4em" aria-label={{ ravage: 'Millions to kill', wreck: 'Factories to destroy', cut: 'Swarm parts to cut down' }[kind]}
				value={val(kind + idx, o[kind][name + '#' + idx] || 0)} oninput={(e) => (counts[kind + idx] = Math.max(0, Math.min(max, Math.round(+e.currentTarget.value || 0))))} /> {after}
			<button class="small" onclick={() => o.setCount(kind, name + '#' + idx, val(kind + idx, o[kind][name + '#' + idx] || 0))}>{o[kind][name + '#' + idx] ? 'Change' : 'Plan'}</button>
			{#if note}<span class="muted">({note})</span>{/if}
			{#if o[kind][name + '#' + idx]}<span class="ok">{o[kind][name + '#' + idx]} planned</span>{/if}
		</div>
	{/if}
{/snippet}

{#if st && v}
	<section class="sc" style="border-color:{col}" data-card={name}>
		<header style="background:{col}22">
			<b style="color:{col}">{name}</b> <span class="muted">{st.color} star{v.dim_stars?.includes(name) ? ', dimmed by a swarm' : ''} · {coord(st.pos)}</span>
			<button class="x" aria-label="Close" onclick={() => g.openStar(null)}>✕</button>
		</header>
		<div class="body">
			{#if sendable}
				<div class="send">
					{#if already}<span class="ok">Fleet '{fleet.name}' is going here.</span>
					{:else}<button class="primary" data-send onclick={send}>Send '{fleet.name}' here</button>{/if}
					{#if sendErr}<div class="err" role="alert">{sendErr}</div>{/if}
				</div>
			{/if}
			{#if v.guards && v.guards.star === name && v.guards.state === 'standing'}
				<p class="err">Guarded by 5 neutral dreadnoughts (they fight anyone who arrives).</p>
			{/if}
			<Passages {g} star={name} pos={st.pos} />
			{#if asOf(sys)}<p class="muted" data-seen>{sys!.seen ? `What you knew on turn ${sys!.seen}; you have nobody there now.` : 'You have seen or heard nothing of who lives here.'}</p>{/if}
			{#if !sys}
				<p class="muted">Not explored yet. Send ships here to find out what is there.</p>
			{:else if !sys.planets.length}
				<p class="muted">No planets.</p>
			{:else}
				{#each sys.planets as p (p.index)}
					<div class="planet">
						<Pic planet={p.type} /> <b>Planet {p.index + 1}</b>: {planetText(p)}
						{#if p.colony}<br /><span class="ok">{colonyText(p)}</span>{/if}
						{#if ghostAt(p.index)}<div data-ghost><span class="plan">Your illusion: others see a colony of yours that looks {ghostAt(p.index)!.look}.</span>
							<label><input type="checkbox" checked={!!o.dispel[name + '#' + p.index]} onchange={(e) => o.setDispel(name + '#' + p.index, e.currentTarget.checked)} /> End it this turn</label></div>{/if}
						{#if mineAt(p.index)?.mask}<br /><span class="muted" data-mask>To others it looks {mineAt(p.index).mask}.</span>{/if}
						{#if mineAt(p.index)?.status === 'conquered' && mineAt(p.index).assimilated_in != null}<br /><span class="err">Its people are being won over: {plural(mineAt(p.index).assimilated_in, 'more turn')}.</span>{/if}
						{#if p.market}<br /><span class="muted" data-market>Market: {marketText(p.market)}</span>{/if}
						{#if mineAt(p.index)?.works}<br /><span class="ok">Terraforming: {worksText(mineAt(p.index).works)}</span>{/if}
						{#if plaguesFor(p).length}
							<label class="release">Release a plague <select value={o.release[name + '#' + p.index] || ''} onchange={(e) => o.setRelease(name + '#' + p.index, e.currentTarget.value || null)}>
								<option value="">no</option>{#each plaguesFor(p) as h (h.id)}<option value={h.id}>{plagueText(h)}</option>{/each}</select></label>
							{#if o.release[name + '#' + p.index]}<div class="ok">Planned. A fleet of yours must be here after this turn's fighting; scouts can be turned away, warships cannot.</div>{/if}
						{/if}
						{#if mineAt(p.index)}
							<br /><span class={g.words!.prodTag(mineAt(p.index)).due ? 'due' : 'muted'}>{g.words!.prodTag(mineAt(p.index)).text}</span>
							{#if mineAt(p.index).status === 'held'}{@render held(p.index, mineAt(p.index))}{/if}
							{@render planetExtra?.(p, mineAt(p.index))}
						{/if}
					</div>
				{/each}
			{/if}
			{#if posts.length}
				<div data-testid="stationed"><b>Stationed here</b> <span class="muted">(cannot leave this star)</span>
					{#each posts as f (f.id)}
						<div class="post" data-post={f.id}><Ships ships={f.ships} loads={f.loads} color={g.colorOf(f.owner)} />{#if f.phantom} <span class="plan">illusion</span>{/if}
							{#if f.damage}<details><summary><span class="err">{plural(damageLines(f.damage).length, 'damaged ship')}</span></summary>{#each damageLines(f.damage) as l, i (i)}<div class="muted">{l}</div>{/each}</details>{/if}
							{#if canOrder}
								{#if f.phantom}<label><input type="checkbox" checked={!!o.dispel[f.id]} onchange={(e) => o.setDispel(f.id, e.currentTarget.checked)} /> End it this turn</label>
								{:else}<button class="small" onclick={() => (g.managing = f.id)}>Manage fleets here…</button>{/if}
								<Standing {g} fleet={f} />
							{/if}
						</div>
					{/each}</div>
			{/if}
			{#if here.length}
				<div class="muted" data-testid="ships-here">Ships here:
					{#each here as f, i (f.id ?? i)}<div>{f.mine ? `'${f.name}'` : f.unknown ? 'Unknown owner' : g.words!.sideName(f.owner)}: <Ships ships={f.ships} dim={f.dim} loads={f.loads} color={g.colorOf(f.owner)} />{#if !f.mine && f.cargo}{' '}(aboard: {cargoText(f.cargo) || 'nothing'}){/if}{#if wayText(f)}{' '}({wayText(f)}){/if}{#if f.told}{' '}<span class="plan" data-told>your people here report this; it may be wrong</span>{/if}</div>{/each}</div>
			{/if}
		</div>
	</section>
{/if}

<style>
	.sc { border: 1px solid; border-radius: 8px; font-size: 0.93em; }
	header { padding: 6px 34px 6px 10px; border-radius: 8px 8px 0 0; position: relative; }
	.x { position: absolute; right: 4px; top: 3px; padding: 2px 7px; background: none; border: 0; color: var(--muted); }
	.body { padding: 4px 10px 8px; }
	.release { display: block; margin: 3px 0; }
	.release select { max-width: 100%; }
	.planet { margin: 4px 0; }
	p { margin: 4px 0; }
	.due { color: var(--accent); font-weight: 600; }
	.send { margin: 4px 0 8px; }
	.plan { color: var(--accent); }
	.count, .post { margin: 3px 0; }
	.small { padding: 2px 8px; font-size: 0.88em; }
</style>
