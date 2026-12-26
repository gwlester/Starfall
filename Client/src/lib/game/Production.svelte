<script lang="ts">
	// Spending a production phase: each colony spends only its own Excess Domestic Product (EDP).
	import { untrack } from 'svelte';
	import type { Json } from '#lib/api.ts';
	import { errorText } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';
	import Pic from './Pic.svelte';
	import { PLANET, nice } from './text.ts';
	import { INST_LABEL, SHIP_LABEL, ckey, factoryCost, factoryLimit, plansFrom, spend, techsAfter, toGo, toOrder, type Plan } from './production.ts';

	let { g, onclose }: { g: Game; onclose: () => void } = $props();
	const P = untrack(() => g.view.production);
	let plans = $state<Record<string, Plan>>(plansFrom(P));
	let err = $state(''), busy = $state(false);
	const mine = $derived(g.colorOf(g.view.me.id));
	const num = (x: string) => Math.max(0, Math.round(+x || 0));
	const techs = $derived(techsAfter(P, plans));
	const gained = (c: Json, t: string) => !P.techs.includes(t) && !c.techs.includes(t);
	const have = (c: Json) => new Set([...techsAfter(P, plans, ckey(c)), ...c.techs]);
	const rtech = (c: Json) => Object.keys(plans[ckey(c)].research)[0] || '';
	const rip = (c: Json) => Object.values(plans[ckey(c)].research)[0] || 0;
	function setResearch(c: Json, tech: string, ip: number) {
		plans[ckey(c)].research = tech && ip ? { [tech]: ip } : tech ? { [tech]: 0 } : {};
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
				: 'Research progress belongs to the colony that pays it; the first colony to pay a tech in full gives it to all your colonies.'} Growth is added first. Emigrants leave in transports (1 EDP each); every 3 emigrants
			bring 1 extra person (up to the limit shown), who needs a transport too. Population over a planet's capacity at the end dies.</p>
		{#each P.colonies as c (ckey(c))}
			{@render colony(c, plans[ckey(c)], spend(P, plans, c), have(c))}
		{:else}<p class="muted">You have no colonies, so there is nothing to spend.</p>{/each}
		<p class="muted">You have: {P.techs.length ? P.techs.map(nice).join(', ') : 'no technology yet'}.{techs.size > P.techs.length ? ` This plan adds: ${[...techs].filter((t) => !P.techs.includes(t)).map(nice).join(', ')}.` : ''}</p>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		<button class="primary" data-submit-production disabled={busy} onclick={submit}>Submit production</button> <button onclick={onclose}>Close</button>
	</div>
</div>

{#snippet colony(c: Json, o: Plan, s: { total: number; transports: number; bonus: number }, hv: Set<string>)}
	<section class="col" data-colony={ckey(c)}>
		<b>{c.star}</b> planet {c.planet + 1}: {PLANET[c.type]}, {c.population} million{c.growth ? ` (+${c.growth} growth)` : ''} of {c.capacity}{c.mineral_rich ? ', mineral-rich' : ''}{c.factories ? `, ${c.factories} factories` : ''}{c.missile_bases ? `, ${c.missile_bases} missile bases` : ''}{c.shield ? ', shielded' : ''}
		{#if c.conquered}<span class="err">conquered colony</span>{/if}
		{#if c.besieged}<span class="err">besieged: no ships</span>{/if}
		{#if !c.pays_ip}<span class="err">no EDP this time (recently conquered)</span>{/if}
		<div>EDP: <b>{c.ip}</b> <span class={c.ip - s.total < 0 ? 'err' : 'muted'} data-testid="spend">spending {s.total}, {c.ip - s.total >= 0 ? `${c.ip - s.total} left over (lost)` : `${s.total - c.ip} too much`}</span></div>
		{#if c.can_emigrate}
			<div class="row">Emigrate <input type="number" min="0" max={c.population_after_growth} value={o.emigrate} oninput={(e) => (o.emigrate = num(e.currentTarget.value))} aria-label="Emigrants (millions)" /> million
				<span class="muted">{o.emigrate ? `→ ${s.transports} transports (${s.bonus} bonus)` : ''} (bonus limit {c.bonus_limit})</span></div>
		{/if}
		{#each c.ship_options as t (t)}
			{@render buyRow(SHIP_LABEL[t] || t, o.ships, t, P.costs.requires.ships[t], hv, c,
				`${P.costs.ships[t].cost} EDP each${P.costs.ships[t].pair ? `, ${P.costs.ships[t].pair} per pair` : ''}`)}
		{/each}
		{#each c.installation_options as t (t)}
			{@render buyRow(INST_LABEL[t] || t, o.installations, t, P.costs.requires.installations[t], hv, c,
				`${t === 'factory' ? factoryCost(hv) : P.costs.installations[t]} EDP each${t === 'factory' && hv.has(P.costs.requires.installations[t]) && factoryLimit(hv, c.population_after_growth) != null ? `, at most ${factoryLimit(hv, c.population_after_growth)} in total (${c.factories} now)` : ''}`)}
		{/each}
		<div class="row" data-research>Research
			<select value={rtech(c)} onchange={(e) => setResearch(c, e.currentTarget.value, rip(c))} aria-label="Research for {c.star} {c.planet + 1}">
				<option value="">(none)</option>
				{#each c.research as r (r.id)}<option value={r.id}>{nice(r.id)} ({toGo(P, plans, c, r)} EDP to go{r.paid ? (P.shared_research ? ', paid so far: ' : ', this colony has paid ') + r.paid : ''})</option>{/each}
			</select>
			<input type="number" min="0" value={rip(c)} oninput={(e) => setResearch(c, rtech(c), num(e.currentTarget.value))} aria-label="Research EDP" /> EDP
		</div>
	</section>
{/snippet}

{#snippet buyRow(label: string, m: Record<string, number>, t: string, req: string | null, hv: Set<string>, c: Json, note: string)}
	<div class={['row', { off: req && !hv.has(req) }]}>
		<Pic ship={t} color={mine} /> {label} <input type="number" min="0" value={m[t] || 0} disabled={!!req && !hv.has(req)} oninput={(e) => (m[t] = num(e.currentTarget.value))} aria-label={label} />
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
