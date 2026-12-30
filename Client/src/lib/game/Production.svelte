<script lang="ts">
	// Spending a production phase: each colony spends only its own Excess Domestic Product (EDP).
	import { onDestroy, untrack } from 'svelte';
	import type { Json } from '#lib/api.ts';
	import { errorText } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';
	import Fold from './Fold.svelte';
	import Tracks from './Tracks.svelte';
	import Pic from './Pic.svelte';
	import { PLANET, isProject, nice, plural } from './text.ts';
	import { DECK, FULL, INST_LABEL, SHIP_LABEL, ckey, collapses, earning, factoryCost, factoryLimit, hardwareText, holds, idle, keepPlans, keptPlans, idleText, illusionText, illusionsLeft, maskOf, most, mostAt, plansFrom, spend, swarmDone, techsAfter, toGo, toOrder, typed, worksTurns, type Plan, type Spent } from './production.ts';

	import { buoysFor, edpFor, kindText, loadText } from './buoys.ts';
	import { pathsAt, payText } from './tracks.ts';

	let { g, kept, onkeep, onclose }: { g: Game; kept: string | null; onkeep: (text: string | null) => void; onclose: () => void } = $props();
	const P = untrack(() => g.view.production);
	let plans = $state<Record<string, Plan>>(untrack(() => keptPlans(P, kept)) ?? plansFrom(P));
	// what is not submitted yet is kept as it is typed, so that the window can be closed and opened again
	let sent = $state(false);
	const unsent = $derived(sent ? null : keepPlans(P, plans));
	$effect(() => { const text = unsent; untrack(() => onkeep(text)); });
	function discard() {
		if (confirm(P.submitted ? 'Discard your changes and go back to the production you submitted?' : 'Discard this production plan and start again?')) plans = plansFrom(P);
	}
	let err = $state(''), busy = $state(false);
	const mine = $derived(g.colorOf(g.view.me.id));
	const techs = $derived(techsAfter(P, plans)), hold = $derived(holds(techs));
	const gained = (c: Json, t: string) => !P.techs.includes(t) && !c.techs.includes(t);
	const have = (c: Json) => new Set([...techsAfter(P, plans, ckey(c)), ...c.techs]);
	/** What a colony pays for: [technology, EDP], in the order they were picked. */
	const pays = (c: Json) => Object.entries(plans[ckey(c)].research);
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
	/** The most EDP that can go into one kind of buoys; the plan keeps how many they buy. */
	const mostBuoys = (c: Json, k: Json) => mostAt(P, plans, c, Infinity, (o, n) => (o.buoys = { ...o.buoys, [k.kind]: buoysFor(c.buoy_offer, k, n) }));
	const storeOf = (c: Json) => (g.view.colonies || []).find((x: Json) => x.star === c.star && x.planet === c.planet)?.buoys ?? {};
	const mostWatch = (c: Json) => mostAt(P, plans, c, Infinity, (o, n) => (o.watch = n));
	const delays: number[] = untrack(() => g.view.plagues?.delays || [0]);
	const delayOf = (c: Json, tech: string) => plans[ckey(c)].delays?.[tech] ?? g.view.plagues?.delay[tech.slice(7)] ?? 0;
	function payFor(c: Json, tech: string, ip: number) {
		const o = plans[ckey(c)];
		if (ip > 0) o.research[tech] = ip;
		else delete o.research[tech];
	}
	const total = $derived(earning(P).reduce((n: number, c: Json) => n + c.ip, 0)), spent = $derived(earning(P).reduce((n: number, c: Json) => n + spend(P, plans, c).total, 0));
	const lost = $derived(earning(P).reduce((n: number, c: Json) => n + Math.max(0, c.ip - spend(P, plans, c).total), 0));
	const only = untrack(() => earning(P).length === 1);
	/** What people and projects cost, and what is asked for, in a few words. */
	const peopleText = (c: Json, o: Plan) => [o.emigrate && `${o.emigrate} million emigrate`, o.terraform && 'terraforming', o.swarm && 'swarm', maskOf(c, o) !== 'none' && 'mask', o.illusions?.length && plural(o.illusions.length, 'illusion'), o.watch && 'counter-intelligence'].filter(Boolean).join(', ');
	const hasPeople = (c: Json) => c.can_emigrate || c.terraform?.most > 0 || c.swarm_offer || c.mask_offer || c.illusion_offer || c.watch_offer;
	/** Out of the way, to look at the map around a colony; the plans stay. */
	function look(c: Json) {
		g.openStar(null);
		g.ping = g.star(c.star).pos;
		g.peek = true;
	}
	function back() {
		g.peek = false;
		g.ping = null;
		g.say('');
	}
	onDestroy(() => { if (g.peek) back(); });
	// ---- moving the window by its title, to see the map under it; once moved, the map can be used ----
	let dlg: HTMLElement, at = $state<{ x: number; y: number } | null>(null), grip: { x: number; y: number } | null = null;
	/** Puts the window's corner there, with enough of its title left on the screen to take hold of again. */
	function place(x: number, y: number) {
		const w = dlg.offsetWidth, keep = 90;
		at = { x: Math.max(keep - w, Math.min(innerWidth - keep, x)), y: Math.max(0, Math.min(innerHeight - 44, y)) };
	}
	function grab(e: PointerEvent) {
		if (e.button !== 0 || (e.target as Element).closest('[data-put-back]')) return;
		const r = dlg.getBoundingClientRect();
		grip = { x: e.clientX - r.left, y: e.clientY - r.top };
		(e.currentTarget as Element).setPointerCapture(e.pointerId);
	}
	function pull(e: PointerEvent) {
		if (grip) place(e.clientX - grip.x, e.clientY - grip.y);
	}
	const ARROWS: Record<string, [number, number]> = { ArrowLeft: [-40, 0], ArrowRight: [40, 0], ArrowUp: [0, -40], ArrowDown: [0, 40] };
	function nudge(e: KeyboardEvent) {
		const by = ARROWS[e.key];
		if (!by) return;
		e.preventDefault();
		const r = dlg.getBoundingClientRect();
		place(r.left + by[0], r.top + by[1]);
	}
	async function submit() {
		if (lost && !g.view.game?.tutorial && !confirm(`${lost} EDP will be lost. Submit anyway?`)) return;      // (a lesson says itself what to buy)
		busy = true;
		const r = await g.call('production', { colonies: toOrder(P, plans) });
		busy = false;
		if (r.ok) {
			sent = true;
			g.say('Production submitted. You can still change it until the turn ends.');
			await g.refreshView();
			onclose();
		} else err = errorText(r);
	}
</script>

<svelte:window onresize={() => at && !g.peek && place(at.x, at.y)} />
{#if g.peek}<div class="back" role="status">Production is waiting. <button class="primary" onclick={back}>Back to production</button></div>{/if}
<div class={["overlay", { away: g.peek, moved: at }]} role="presentation" onclick={(e) => !at && e.target === e.currentTarget && onclose()}>
	<div class="dlg" bind:this={dlg} style:left={at && at.x + 'px'} style:top={at && at.y + 'px'} role="dialog" aria-modal={!at} aria-labelledby="prTitle">
		<!-- svelte-ignore a11y_no_static_element_interactions (the button in it does the same with the arrow keys) -->
		<div class="head" data-move onpointerdown={grab} onpointermove={pull} onpointerup={() => (grip = null)} onpointercancel={() => (grip = null)}>
			<button class="grip" onkeydown={nudge} aria-label="Move this window with the arrow keys" title="Drag to move this window and see the map under it">✥</button>
			<h2 id="prTitle">Production at the end of turn {P.production_turn}</h2>
			{#if at}<button data-put-back onclick={() => (at = null)}>Put back</button>{/if}
		</div>
		<p class="muted">Each colony spends only its own Excess Domestic Product (EDP); unspent EDP is lost. {P.shared_research
				? 'Your colonies share research: what any of them pays for a tech adds up, and once paid in full all have it.'
				: 'Research progress belongs to the colony that pays it; the first colony to pay a tech in full gives it to all your colonies.'} Growth is added first. Emigrants leave in transports (1 EDP each{hold > 1 ? `, for ${hold} million people` : ''}); every 3 emigrants
			bring 1 extra person (up to the limit shown), who needs {hold > 1 ? 'room' : 'a transport'} too. {P.crowding ? `People over a planet's capacity stay alive but earn nothing, and the colony loses 1 EDP for every ${P.crowding} million of them.${P.colonies.some((c: Json) => c.collapse) ? ' With twice as many people as it has room for, it collapses.' : ''}` : "Population over a planet's capacity at the end dies."}</p>
		{#if P.colonies.length}<p><b data-testid="allotted">{spent} out of {total} allocated</b>{#if lost}{' '}<span class="left">({lost} left)</span>{/if}</p>{/if}
		{#each earning(P) as c (ckey(c))}
			{@render colony(c, plans[ckey(c)], spend(P, plans, c), have(c))}
		{:else}{#if !P.colonies.length}<p class="muted">You have no colonies, so there is nothing to spend.</p>{/if}{/each}
		{#if idle(P).length}<p class="muted" data-idle>Nothing to spend: {idle(P).map(idleText).join(', ')}.</p>{/if}
		<p class="muted">You have: {P.techs.length ? P.techs.map(nice).join(', ') : 'no technology yet'}.{[...techs].some((t) => !P.techs.includes(t) && !isProject(t)) ? ` This plan adds: ${[...techs].filter((t) => !P.techs.includes(t) && !isProject(t)).map(nice).join(', ')}.` : ''}</p>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		{#if unsent}<p class="muted" data-unsent>{P.submitted ? 'You changed this after submitting it. Until you submit again, what you submitted before counts.' : 'Not submitted yet. You can close this and finish it later in the turn, but only submitted production counts.'}</p>{/if}
		<button class="primary" data-submit-production disabled={busy} onclick={submit}>Submit production</button> <button disabled={busy} onclick={onclose}>{unsent ? 'Save and close' : 'Close'}</button>
		{#if unsent}<button disabled={busy} onclick={discard}>Discard changes</button>{/if}
	</div>
</div>

{#snippet colony(c: Json, o: Plan, s: Spent, hv: Set<string>)}
	<section class="col" data-colony={ckey(c)}>
	<button class="look" onclick={() => look(c)} aria-label="Show {c.star} on the map" title="Show {c.star} on the map">⌖ Map</button>
	<Fold {g} id="prod{P.production_turn}:{ckey(c)}" start={only}>
		{#snippet line()}<b>{c.star}</b> planet {c.planet + 1}: <span class={c.ip === s.total ? 'ok' : c.ip < s.total ? 'err' : 'left'} data-testid="spend">{s.total} out of {c.ip} allocated</span>
			{#if collapses(c, o)}{' '}<b class="err">will collapse</b>{/if}{#if c.conquered}{' '}<span class="err">conquered colony</span>{/if}{#if c.besieged}{' '}<span class="err">besieged: no ships</span>{/if}{#if c.crowded}{' '}<span class="err">overcrowded</span>{/if}{/snippet}
		<div class="muted">{PLANET[c.type]}, {c.population} million{c.growth ? ` (+${c.growth} growth)` : ''} of {c.capacity}{c.mineral_rich ? ', mineral-rich' : ''}{c.factories ? `, ${c.factories} factories` : ''}{c.missile_bases ? `, ${c.missile_bases} missile bases` : ''}{c.shield ? ', shielded' : ''}</div>
		{#if c.food || c.traded}<div class="muted">Of these, {[c.food && `${c.food} from food grown on unused land`, c.traded && `${c.traded} from trade`].filter(Boolean).join(' and ')}.</div>{/if}
		{#if c.crowded}<div class="err">Overcrowded: {c.population_after_growth - c.capacity} million people too many earn nothing and cost {c.crowded} EDP.</div>{/if}
		{#if collapses(c, o)}<div class="err" role="alert" data-collapse><b>This colony will collapse:</b> {c.collapse.to ? `only ${c.collapse.to} million people will be left` : 'nobody will be left'}.{c.can_emigrate ? ` To prevent it, fewer than ${c.collapse.at} million may stay.` : ''}</div>
		{:else if c.crowded && c.collapse}<div class="muted">It collapses if {c.collapse.at} million people or more stay.</div>{/if}
		{#if c.ship_options.length || c.installation_options.length || c.buoy_offer}
			<Fold {g} id="hardware:{ckey(c)}">
				{#snippet line()}<h3>Buy hardware</h3> {@render part(s.hardware, hardwareText(o))}{/snippet}
		{#each c.ship_options as t (t)}
			{@render buyRow(SHIP_LABEL[t] || t, 'ships', t, P.costs.requires.ships[t], hv, c,
				`${P.costs.ships[t].cost} EDP each${P.costs.ships[t].pair ? `, ${P.costs.ships[t].pair} per pair` : ''}${DECK[t] ? `, room for ${DECK[t]} patrol boats` : ''}`)}
		{/each}
		{#each c.installation_options as t (t)}
			{@render buyRow(INST_LABEL[t] || t, 'installations', t, P.costs.requires.installations[t], hv, c,
				`${t === 'factory' ? factoryCost(hv) : P.costs.installations[t]} EDP each${t === 'factory' && hv.has(P.costs.requires.installations[t]) && factoryLimit(hv, c.population_after_growth) != null ? `, at most ${factoryLimit(hv, c.population_after_growth)} in total (${c.factories} now)` : t in FULL && c[FULL[t][0]] ? `, ${c[FULL[t][0]]} of ${FULL[t][1]} there` : ''}`)}
		{/each}
		{#if c.buoy_offer}
			<div data-buoys>
				{#each c.buoy_offer.kinds as k (k.kind)}
					<div class="row">Sensor buoys{c.buoy_offer.kinds.length > 1 ? ` (${kindText(k.kind)})` : ''} <input type="number" min="0" max={mostBuoys(c, k)} value={edpFor(c.buoy_offer, k, o.buoys?.[k.kind] || 0)} oninput={(e) => (o.buoys = { ...o.buoys, [k.kind]: buoysFor(c.buoy_offer, k, typed(e, mostBuoys(c, k))) })} aria-label="Sensor buoys EDP{c.buoy_offer.kinds.length > 1 ? ` (${kindText(k.kind)})` : ''}" /> EDP
						<span class="muted">{o.buoys?.[k.kind] ? `for ${plural(o.buoys[k.kind], 'buoy')} · ` : ''}{c.buoy_offer.kinds.length > 1 ? `size ${k.size}` : `they see ${kindText(k.kind).replace(', ', ' far for ')}`}</span></div>
				{/each}
				<div class="muted">{c.buoy_offer.per}{c.buoy_offer.kinds.length > 1 ? ' sizes of buoys' : ''} for 1 EDP. In the warehouse: {loadText(storeOf(c), g.view.buoys.sizes)}.</div>
			</div>
		{/if}
			</Fold>
		{/if}
		{#if c.research.length}
			<div data-research>
			<Fold {g} id="research:{ckey(c)}">
				{#snippet line()}<h3>Research</h3> {@render part(s.research, payText(o.research))}{/snippet}
				<Tracks {g} list={pathsAt(g.view.research, c)} at="pay:{ckey(c)}" pays={o.research}>
					{#snippet pay(t: Json)}{@render amount(c, t.id, o, mostResearch(c, t.id, without(c, t.id)))}{/snippet}
				</Tracks>
			</Fold>
			</div>
		{/if}
		{#if hasPeople(c)}
			<Fold {g} id="people:{ckey(c)}">
				{#snippet line()}<h3>People and projects</h3> {@render part(s.people, peopleText(c, o))}{/snippet}
		{#if c.can_emigrate}
			<div class="row">Emigrate <input type="number" min="0" max={mostPeople(c)} value={o.emigrate} oninput={(e) => (o.emigrate = typed(e, mostPeople(c)))} aria-label="Emigrants (millions)" /> million
				<span class="muted">{o.emigrate ? `→ ${plural(s.transports, 'transport')} (${s.bonus} bonus)` : ''} (bonus limit {c.bonus_limit})</span></div>
		{/if}
		{#if c.terraform && c.terraform.most > 0}
			<div class="row" data-terraform>Terraform into {PLANET[c.terraform.to]} <input type="number" min="0" max={mostWorks(c)} value={o.terraform || 0} disabled={mostWorks(c) < c.terraform.least} oninput={(e) => (o.terraform = typed(e, mostWorks(c)))} aria-label="Terraforming EDP" /> EDP
				<span class={(o.terraform || 0) > 0 && (o.terraform || 0) < c.terraform.least ? 'err' : 'muted'}>{c.terraform.least ? `at least ${c.terraform.least} to start, ` : `${c.terraform.put} put in, `}at most {c.terraform.most} more{worksTurns(c.terraform, o.terraform || 0) ? ` · done in ${plural(worksTurns(c.terraform, o.terraform || 0)!, 'turn')}` : ''}</span></div>
		{/if}
		{#if c.swarm_offer}
			<div class="row" data-swarm>Swarm <input type="number" min="0" max={mostSwarm(c)} value={o.swarm || 0} disabled={!mostSwarm(c)} oninput={(e) => (o.swarm = typed(e, mostSwarm(c)))} aria-label="Swarm EDP" /> EDP
				<span class="muted">{c.swarm_offer.pieces} of {c.swarm_offer.parts} parts there{c.swarm_offer.put ? `, ${c.swarm_offer.put} EDP put into the next` : ''}; {c.swarm_offer.cost} EDP each, and each earns {c.swarm_offer.earns} here{swarmDone(c.swarm_offer, o.swarm || 0) ? ` · finishes ${plural(swarmDone(c.swarm_offer, o.swarm || 0), 'part')}` : ''}</span></div>
		{/if}
		{#if c.watch_offer}
			<div class="row" data-watch>Counter-intelligence <input type="number" min="0" max={mostWatch(c)} value={o.watch || 0} oninput={(e) => (o.watch = typed(e, mostWatch(c)))} aria-label="Counter-intelligence EDP" /> EDP
				<span class="muted">until the next production here{c.watch_offer.now ? `; last time ${c.watch_offer.now}` : ''}</span></div>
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
			</Fold>
		{/if}
	</Fold>
	</section>
{/snippet}

{#snippet part(ip: number, text: string)}{#if text}<span class="ok">{text}: {ip} EDP</span>{:else}<span class="muted">nothing yet</span>{/if}{/snippet}

{#snippet amount(c: Json, tech: string, o: Plan, max: number)}
	<div class="row">
		<input type="number" min="0" {max} value={o.research[tech] ?? 0} disabled={!max && !o.research[tech]} oninput={(e) => payFor(c, tech, typed(e, max))} aria-label="EDP for {nice(tech)}" /> EDP
		<button disabled={(o.research[tech] ?? 0) === max} onclick={() => payFor(c, tech, max)} title="As much as this colony has left, and this technology still needs">Max</button>
		{#if !max}<span class="muted">{toGo(P, plans, c, c.research.find((r: Json) => r.id === tech)) ? 'nothing left to spend here' : 'your other colonies pay for all of it'}</span>{/if}
		{#if isProject(tech)}
			<span class="muted">a try works in {g.view.plagues.chance[tech.slice(7)] ?? 0}% of cases</span>
			{#if delays.length > 1}<label>Breaks out <select value={delayOf(c, tech)} onchange={(e) => (o.delays = { ...o.delays, [tech]: +e.currentTarget.value })}>
				{#each delays as d (d)}<option value={d}>{d ? `about ${d} turns after release` : 'at once'}</option>{/each}</select></label>{/if}
		{/if}
	</div>
{/snippet}

{#snippet buyRow(label: string, kind: 'ships' | 'installations', t: string, req: string | null, hv: Set<string>, c: Json, note: string)}
	<div class={['row', { off: req && !hv.has(req) }]}>
		<Pic ship={t} color={mine} /> {label} <input type="number" min="0" max={mostToBuy(c, kind, t, hv)} value={plans[ckey(c)][kind][t] || 0} disabled={!!req && !hv.has(req)} oninput={(e) => (plans[ckey(c)][kind][t] = typed(e, mostToBuy(c, kind, t, hv)))} aria-label={label} />
		<span class="muted">{note}{req && !hv.has(req) ? ` · needs ${nice(req)}` : req && gained(c, req) ? " · unlocked by this plan's research" : ''}</span>
	</div>
{/snippet}

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 0 14px 14px; width: min(760px, 96vw); max-height: 92vh; overflow: auto; scroll-padding-top: 48px; }
	.overlay.moved { background: none; pointer-events: none; }      /* the map shows, and can be used */
	.overlay.moved .dlg { position: absolute; pointer-events: auto; box-shadow: 0 6px 24px #000a; }
	.overlay.away { display: none; }
	.head { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 8px; margin: 0 -14px; padding: 10px 14px 6px; background: var(--panel); cursor: move; touch-action: none; user-select: none; }
	.head h2 { flex: 1; margin: 0; }
	.grip { padding: 2px 8px; cursor: move; touch-action: none; }
	.back { position: fixed; top: 56px; left: 50%; transform: translateX(-50%); z-index: 50; background: var(--panel); border: 1px solid var(--accent); border-radius: 10px; padding: 6px 10px; box-shadow: 0 4px 18px #0008; white-space: nowrap; }
	@media (max-width: 899px) { .back { top: auto; bottom: 92px; } }      /* over the map, above the folded panels */
	h2 { font-size: 1.1em; }
	.left { color: var(--accent); }
	.look { float: right; padding: 2px 8px; font-size: 0.9em; }
	.col { border: 1px solid var(--border); border-radius: 8px; padding: 6px 8px; margin: 8px 0; }
	.row { margin: 4px 0; display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
	.row.off { opacity: 0.5; }
	.row input[type='number'] { width: 5em; }
	select { max-width: 100%; }
</style>
