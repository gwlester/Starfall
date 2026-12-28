<script lang="ts">
	// Spending a production phase: each colony spends only its own Excess Domestic Product (EDP).
	import { untrack } from 'svelte';
	import type { Json } from '#lib/api.ts';
	import { errorText } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';
	import Pic from './Pic.svelte';
	import { PLANET, isProject, nice, plural } from './text.ts';
	import { DECK, FULL, INST_LABEL, SHIP_LABEL, ckey, collapses, factoryCost, factoryLimit, holds, illusionText, illusionsLeft, maskOf, mostAt, plansFrom, spend, swarmDone, techsAfter, toGo, toOrder, typed, worksTurns, type Plan } from './production.ts';

	let { g, onclose }: { g: Game; onclose: () => void } = $props();
	const P = untrack(() => g.view.production);
	let plans = $state<Record<string, Plan>>(plansFrom(P));
	let err = $state(''), busy = $state(false);
	const mine = $derived(g.colorOf(g.view.me.id));
	const techs = $derived(techsAfter(P, plans)), hold = $derived(holds(techs));
	const gained = (c: Json, t: string) => !P.techs.includes(t) && !c.techs.includes(t);
	const have = (c: Json) => new Set([...techsAfter(P, plans, ckey(c)), ...c.techs]);
	/** What a colony pays for: [technology, EDP], in the order they were picked. */
	const pays = (c: Json) => Object.entries(plans[ckey(c)].research);
	const free = (c: Json) => c.research.filter((r: Json) => !(r.id in plans[ckey(c)].research));
	/** The most each box can take: what the colony can still pay for, and no more than the rules allow. */
	const mostPeople = (c: Json) => mostAt(P, plans, c, c.population_after_growth, (o, n) => (o.emigrate = n));
	const mostResearch = (c: Json, tech: string, others: Record<string, number>) => {
		const r = c.research.find((x: Json) => x.id === tech), cap = (c.research_cap ?? Infinity) - Object.values(others).reduce((a, b) => a + b, 0);
		return r ? mostAt(P, plans, c, Math.min(toGo(P, plans, c, r), cap), (o, n) => (o.research = { ...others, [tech]: n })) : 0;
	};
	const without = (c: Json, tech: string) => Object.fromEntries(pays(c).filter(([t]) => t !== tech));
	const mostToBuy = (c: Json, kind: 'ships' | 'installations', t: string, hv: Set<string>) => {
		const all = t === 'factory' ? (factoryLimit(hv, c.population_after_growth) ?? Infinity) - c.factories : t === 'planet_shield' ? (c.shield ? 0 : 1) : t === 'climate_control' ? (plans[ckey(c)].terraform ? 0 : 1) : t in FULL ? FULL[t][1] - (c[FULL[t][0]] || 0) : Infinity;
		return mostAt(P, plans, c, all, (o, n) => (o[kind][t] = n));
	};
	// ---- illusions: what is being put together, for one colony at a time ----
	let ghost = $state<{ at: string; what: string; count: number; look: string }>({ at: '', what: '', count: 5, look: 'strong' });
	const wishes = $derived(new Set(Object.values(plans).flatMap((o) => (o.illusions ?? []).flatMap((i) => ('star' in i ? [i.star + '#' + i.planet] : [])))));
	const spots = $derived(((g.view.foresight?.illusions?.places ?? []) as Json[]).filter((p) => !wishes.has(ckey(p))));
	const pickedGhost = (c: Json) => (ghost.at === ckey(c) && ghost.what ? ghost.what : 'ship:' + c.illusion_offer.ships.at(-1));
	function conjure(c: Json) {
		const [kind, what, planet] = pickedGhost(c).split(':'), o = plans[ckey(c)];
		o.illusions = [...(o.illusions ?? []), kind === 'ship' ? { ship: what, count: Math.max(1, Math.min(c.illusion_offer.most, Math.round(ghost.count || 1))) } : { star: what, planet: +planet, look: ghost.look }];
		ghost.what = '';
	}
	const mostWorks = (c: Json) => mostAt(P, plans, c, plans[ckey(c)].installations.climate_control ? 0 : c.terraform.most, (o, n) => (o.terraform = n));
	const mostSwarm = (c: Json) => mostAt(P, plans, c, c.swarm_offer.most, (o, n) => (o.swarm = n));
	const delays: number[] = untrack(() => g.view.plagues?.delays || [0]);
	const delayOf = (c: Json, tech: string) => plans[ckey(c)].delays?.[tech] ?? g.view.plagues?.delay[tech.slice(7)] ?? 0;
	/** Pay for `to` in place of `from` (none: one more; to none: no longer), with as much of the EDP as it can take. */
	function pickResearch(c: Json, from: string, to: string) {
		const o = plans[ckey(c)], ip = to ? Math.min(o.research[from] || 0, mostResearch(c, to, without(c, from))) : 0;
		const kept = pays(c).flatMap(([t, n]): [string, number][] => (t !== from ? [[t, n]] : to ? [[to, ip]] : []));
		o.research = Object.fromEntries(from || !to ? kept : [...kept, [to, 0]]);
	}
	async function submit() {
		busy = true;
		const r = await g.call('production', { colonies: toOrder(P, plans) });
		busy = false;
		if (r.ok) {
			g.say('Production submitted. You can still change it until the turn ends.');
			await g.refreshView();
			onclose();
		} else err = errorText(r);
	}
</script>

<div class="overlay" role="presentation" onclick={(e) => e.target === e.currentTarget && onclose()}>
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="prTitle">
		<h2 id="prTitle">Production at the end of turn {P.production_turn}</h2>
		<p class="muted">Each colony spends only its own Excess Domestic Product (EDP); unspent EDP is lost. {P.shared_research
				? 'Your colonies share research: what any of them pays for a tech adds up, and once paid in full all have it.'
				: 'Research progress belongs to the colony that pays it; the first colony to pay a tech in full gives it to all your colonies.'} Growth is added first. Emigrants leave in transports (1 EDP each{hold > 1 ? `, for ${hold} million people` : ''}); every 3 emigrants
			bring 1 extra person (up to the limit shown), who needs {hold > 1 ? 'room' : 'a transport'} too. {P.crowding ? `People over a planet's capacity stay alive but earn nothing, and the colony loses 1 EDP for every ${P.crowding} million of them.${P.colonies.some((c: Json) => c.collapse) ? ' With twice as many people as it has room for, it collapses.' : ''}` : "Population over a planet's capacity at the end dies."}</p>
		{#each P.colonies as c (ckey(c))}
			{@render colony(c, plans[ckey(c)], spend(P, plans, c), have(c))}
		{:else}<p class="muted">You have no colonies, so there is nothing to spend.</p>{/each}
		<p class="muted">You have: {P.techs.length ? P.techs.map(nice).join(', ') : 'no technology yet'}.{[...techs].some((t) => !P.techs.includes(t) && !isProject(t)) ? ` This plan adds: ${[...techs].filter((t) => !P.techs.includes(t) && !isProject(t)).map(nice).join(', ')}.` : ''}</p>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		<button class="primary" data-submit-production disabled={busy} onclick={submit}>Submit production</button> <button onclick={onclose}>Close</button>
	</div>
</div>

{#snippet colony(c: Json, o: Plan, s: { total: number; transports: number; bonus: number }, hv: Set<string>)}
	<section class="col" data-colony={ckey(c)}>
		<b>{c.star}</b> planet {c.planet + 1}: {PLANET[c.type]}, {c.population} million{c.growth ? ` (+${c.growth} growth)` : ''} of {c.capacity}{c.mineral_rich ? ', mineral-rich' : ''}{c.factories ? `, ${c.factories} factories` : ''}{c.missile_bases ? `, ${c.missile_bases} missile bases` : ''}{c.shield ? ', shielded' : ''}
		{#if c.conquered}<span class="err">conquered colony</span>{/if}
		{#if c.besieged}<span class="err">besieged: no ships</span>{/if}
		{#if c.assimilated_in != null}<span class="ok">no EDP: its people are being won over ({plural(c.assimilated_in, 'more turn')})</span>
		{:else if !c.pays_ip}<span class="err">no EDP this time (recently conquered)</span>{/if}
		<div>EDP: <b>{c.ip}</b> <span class={c.ip - s.total < 0 ? 'err' : 'muted'} data-testid="spend">spending {s.total}, {c.ip - s.total >= 0 ? `${c.ip - s.total} left over (lost)` : `${s.total - c.ip} too much`}</span></div>
		{#if c.food || c.traded}<div class="muted">Of these, {[c.food && `${c.food} from food grown on unused land`, c.traded && `${c.traded} from trade`].filter(Boolean).join(' and ')}.</div>{/if}
		{#if c.crowded}<div class="err">Overcrowded: {c.population_after_growth - c.capacity} million people too many earn nothing and cost {c.crowded} EDP.</div>{/if}
		{#if collapses(c, o)}<div class="err" role="alert" data-collapse><b>This colony will collapse:</b> {c.collapse.to ? `only ${c.collapse.to} million people will be left` : 'nobody will be left'}.{c.can_emigrate ? ` To prevent it, fewer than ${c.collapse.at} million may stay.` : ''}</div>
		{:else if c.crowded && c.collapse}<div class="muted">It collapses if {c.collapse.at} million people or more stay.</div>{/if}
		{#if c.can_emigrate}
			<div class="row">Emigrate <input type="number" min="0" max={mostPeople(c)} value={o.emigrate} oninput={(e) => (o.emigrate = typed(e, mostPeople(c)))} aria-label="Emigrants (millions)" /> million
				<span class="muted">{o.emigrate ? `→ ${plural(s.transports, 'transport')} (${s.bonus} bonus)` : ''} (bonus limit {c.bonus_limit})</span></div>
		{/if}
		{#each c.ship_options as t (t)}
			{@render buyRow(SHIP_LABEL[t] || t, 'ships', t, P.costs.requires.ships[t], hv, c,
				`${P.costs.ships[t].cost} EDP each${P.costs.ships[t].pair ? `, ${P.costs.ships[t].pair} per pair` : ''}${DECK[t] ? `, room for ${DECK[t]} patrol boats` : ''}`)}
		{/each}
		{#each c.installation_options as t (t)}
			{@render buyRow(INST_LABEL[t] || t, 'installations', t, P.costs.requires.installations[t], hv, c,
				`${t === 'factory' ? factoryCost(hv) : P.costs.installations[t]} EDP each${t === 'factory' && hv.has(P.costs.requires.installations[t]) && factoryLimit(hv, c.population_after_growth) != null ? `, at most ${factoryLimit(hv, c.population_after_growth)} in total (${c.factories} now)` : t in FULL && c[FULL[t][0]] ? `, ${c[FULL[t][0]]} of ${FULL[t][1]} there` : ''}`)}
		{/each}
		{#if c.terraform && c.terraform.most > 0}
			<div class="row" data-terraform>Terraform into {PLANET[c.terraform.to]} <input type="number" min="0" max={mostWorks(c)} value={o.terraform || 0} disabled={mostWorks(c) < c.terraform.least} oninput={(e) => (o.terraform = typed(e, mostWorks(c)))} aria-label="Terraforming EDP" /> EDP
				<span class={(o.terraform || 0) > 0 && (o.terraform || 0) < c.terraform.least ? 'err' : 'muted'}>{c.terraform.least ? `at least ${c.terraform.least} to start, ` : `${c.terraform.put} put in, `}at most {c.terraform.most} more{worksTurns(c.terraform, o.terraform || 0) ? ` · done in ${plural(worksTurns(c.terraform, o.terraform || 0)!, 'turn')}` : ''}</span></div>
		{/if}
		{#if c.swarm_offer}
			<div class="row" data-swarm>Swarm <input type="number" min="0" max={mostSwarm(c)} value={o.swarm || 0} disabled={!mostSwarm(c)} oninput={(e) => (o.swarm = typed(e, mostSwarm(c)))} aria-label="Swarm EDP" /> EDP
				<span class="muted">{c.swarm_offer.pieces} of {c.swarm_offer.parts} parts there{c.swarm_offer.put ? `, ${c.swarm_offer.put} EDP put into the next` : ''}; {c.swarm_offer.cost} EDP each, and each earns {c.swarm_offer.earns} here{swarmDone(c.swarm_offer, o.swarm || 0) ? ` · finishes ${plural(swarmDone(c.swarm_offer, o.swarm || 0), 'part')}` : ''}</span></div>
		{/if}
		{#if c.mask_offer}
			<div class="row" data-mask><label>To others it looks <select value={maskOf(c, o)} onchange={(e) => (o.mask = e.currentTarget.value)}>
				<option value="none">as it is</option>{#each c.mask_offer.kinds as k (k)}<option value={k}>{k}</option>{/each}</select></label>
				<span class="muted">a mask costs {c.mask_offer.cost} EDP at each production</span></div>
		{/if}
		{#if c.illusion_offer && (illusionsLeft(P, plans) > 0 || o.illusions?.length)}
			<div data-illusions>
				{#if illusionsLeft(P, plans) > 0}
					<div class="row"><label>Illusion of <select value={pickedGhost(c)} onchange={(e) => { ghost.at = ckey(c); ghost.what = e.currentTarget.value; }}>
						{#each c.illusion_offer.ships as t (t)}<option value={'ship:' + t}>a fleet of {nice(t)}s</option>{/each}
						{#each spots as p (ckey(p))}<option value={`star:${p.star}:${p.planet}`}>a colony at {p.star} planet {p.planet + 1}</option>{/each}</select></label>
						{#if pickedGhost(c).startsWith('ship')}<input type="number" min="1" max={c.illusion_offer.most} bind:value={ghost.count} aria-label="Ships shown" />
						{:else}<select bind:value={ghost.look} aria-label="How the colony looks">{#each c.illusion_offer.looks as k (k)}<option>{k}</option>{/each}</select>{/if}
						<button disabled={c.ip - s.total < c.illusion_offer.cost} onclick={() => conjure(c)}>Add</button>
						<span class="muted">{c.illusion_offer.cost} EDP each; {illusionsLeft(P, plans)} more possible</span></div>
				{/if}
				{#each o.illusions ?? [] as i, n (illusionText(i) + n)}<div class="ok">Illusion of {illusionText(i)} <button onclick={() => (o.illusions = o.illusions!.filter((_, k) => k !== n))}>Remove</button></div>{/each}
			</div>
		{/if}
		<div data-research>
			{#each pays(c) as [tech, ip], i (i)}
				<div class="row">{i ? 'and' : 'Research'}
					{@render technologies(c, tech, i ? `Research ${i + 1} for ${c.star} ${c.planet + 1}` : `Research for ${c.star} ${c.planet + 1}`)}
					<input type="number" min="0" max={mostResearch(c, tech, without(c, tech))} value={ip} oninput={(e) => (plans[ckey(c)].research[tech] = typed(e, mostResearch(c, tech, without(c, tech))))} aria-label={i ? `EDP for ${nice(tech)}` : 'Research EDP'} /> EDP
					{#if isProject(tech)}
						<span class="muted">a try works in {g.view.plagues.chance[tech.slice(7)] ?? 0}% of cases</span>
						{#if delays.length > 1}<label>Breaks out <select value={delayOf(c, tech)} onchange={(e) => (plans[ckey(c)].delays = { ...plans[ckey(c)].delays, [tech]: +e.currentTarget.value })}>
							{#each delays as d (d)}<option value={d}>{d ? `about ${d} turns after release` : 'at once'}</option>{/each}</select></label>{/if}
					{/if}
				</div>
			{:else}<div class="row">Research {@render technologies(c, '', `Research for ${c.star} ${c.planet + 1}`)}</div>{/each}
			{#if pays(c).length && free(c).length}<div class="row">and <select value="" onchange={(e) => { pickResearch(c, '', e.currentTarget.value); e.currentTarget.value = ''; }} aria-label="Another technology for {c.star} {c.planet + 1}">
				<option value="">another technology…</option>{#each free(c) as r (r.id)}{@render technology(c, r)}{/each}</select></div>{/if}
		</div>
	</section>
{/snippet}

{#snippet technology(c: Json, r: Json)}<option value={r.id}>{nice(r.id)} ({toGo(P, plans, c, r)} EDP to go{r.paid ? (P.shared_research ? ', paid so far: ' : ', this colony has paid ') + r.paid : ''})</option>{/snippet}

{#snippet technologies(c: Json, tech: string, label: string)}
	<select value={tech} onchange={(e) => pickResearch(c, tech, e.currentTarget.value)} aria-label={label}>
		<option value="">(none)</option>
		{#each c.research.filter((r: Json) => r.id === tech || !(r.id in plans[ckey(c)].research)) as r (r.id)}{@render technology(c, r)}{/each}
	</select>
{/snippet}

{#snippet buyRow(label: string, kind: 'ships' | 'installations', t: string, req: string | null, hv: Set<string>, c: Json, note: string)}
	<div class={['row', { off: req && !hv.has(req) }]}>
		<Pic ship={t} color={mine} /> {label} <input type="number" min="0" max={mostToBuy(c, kind, t, hv)} value={plans[ckey(c)][kind][t] || 0} disabled={!!req && !hv.has(req)} oninput={(e) => (plans[ckey(c)][kind][t] = typed(e, mostToBuy(c, kind, t, hv)))} aria-label={label} />
		<span class="muted">{note}{req && !hv.has(req) ? ` · needs ${nice(req)}` : req && gained(c, req) ? " · unlocked by this plan's research" : ''}</span>
	</div>
{/snippet}

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(760px, 96vw); max-height: 92vh; overflow: auto; }
	h2 { margin: 0 0 6px; font-size: 1.1em; }
	.col { border: 1px solid var(--border); border-radius: 8px; padding: 6px 8px; margin: 8px 0; }
	.row { margin: 4px 0; display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
	.row.off { opacity: 0.5; }
	.row input[type='number'] { width: 5em; }
	select { max-width: 100%; }
</style>
