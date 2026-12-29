<script lang="ts">
	// Orders for the selected fleet: where it goes, landing colonists, the capital (Capture the Flag), renaming and
	// reorganizing. Every change saves itself.
	import type { Json } from '#lib/api.ts';
	import { errorText } from '#lib/api.ts';
	import { untrack, type Snippet } from 'svelte';
	import type { Game } from './game.svelte.ts';
	import { PLANET, aboard, cargoText, damageLines, holdOf, isTrader, marketText, placeDest, planetText, plural } from './text.ts';
	import { atEnd, endText, ways, wayOf, wayText } from './passages.ts';
	import { boatsText, typed } from './production.ts';
	import { bestFirst, countOf, kindText, lineText, loadText, spaceOf, storeAt, type Lay, type Line, type Load } from './buoys.ts';
	import ManageFleets from './ManageFleets.svelte';

	let { g, f, extra }: { g: Game; f: Json; extra?: Snippet<[Json]> } = $props();
	const o = $derived(g.orders);
	const v = $derived(g.view);
	const planned = $derived(f.id in o.moves ? o.moves[f.id] : undefined);
	const going = $derived(planned !== undefined ? planned : f.destination);
	const changed = $derived(planned !== undefined && JSON.stringify(planned) !== JSON.stringify(f.destination ?? null));
	const turns = $derived((o.previews[f.id]?.stops || (planned === undefined || !changed ? f.stops : null) || []).length);
	let managing = $state(false);

	// ---- wormholes and gates ----
	const all = $derived(ways(v, (n) => g.star(n).pos));
	const given = $derived(o.jumps[f.id]);
	const jump = $derived(wayOf(all, given ?? (f.id in o.moves ? null : f.jump)));
	/** Those where this fleet is. (The card of a star, or of an end in empty space, sends one there from elsewhere.) */
	const choices = $derived(all.filter((w) => atEnd(f, w.near)));
	let which = $state(''), jumpErr = $state('');
	$effect(() => {
		const now = jump?.key ?? choices[0]?.key ?? '';
		void f.id;
		untrack(() => { which = now; jumpErr = ''; });
	});
	const chosen = $derived(all.find((w) => w.key === which));

	// ---- colonize ----
	/** Million people on board. */
	const tr = $derived(aboard(f)), carriers = $derived((f.ships.transport || 0) + (f.ships.transport_cet || 0));
	const each = $derived(Object.values((f.loads || {}) as Record<string, number[]>).flat().join(', '));
	const sys = $derived(f.at ? g.systems.get(f.at) : null);
	/** A habitat ship will be unfolded where this fleet lands its people. */
	const newHome = $derived(Object.keys(o.unfold).some((id) => { const x = g.words!.fleetOf(id), to = id in o.moves ? o.moves[id] : x?.destination, my = going ?? f.at; return !!x && !!my && (to ?? x.at) === my; }));
	const landings = $derived(o.debarks[f.id] ?? []);
	const key = (d: { planet: number | null; want: string | null }) => (d.planet != null ? 'p:' + d.planet : 'w:' + (d.want ?? 'any'));
	const place = (t: string) => ({ planet: t.startsWith('p:') ? +t.slice(2) : null, want: t.startsWith('w:') ? t.slice(2) : null });
	const closed = (p: Json) => (p.colony && p.colony.owner !== v.me.id) || (p.type === 'barren' && !f.ships.transport_cet);
	let count = $state(0), target = $state('');
	const picked = $derived(sys?.planets.find((p: Json) => 'p:' + p.index === target));
	const deb = $derived(landings.find((d) => key(d) === target));
	/** People not yet promised to another landing. */
	const free = $derived(Math.max(0, tr - landings.reduce((n, d) => n + (key(d) === target ? 0 : d.count), 0)));
	const plans = $derived(JSON.stringify([f.id, f.at, tr, landings]));
	function pick(t: string) {
		target = t;
		count = deb ? deb.count : free;
	}
	// Whenever the plan changes, offer the next planet for the people who are left.
	$effect(() => {
		void plans;
		untrack(() => {
			const left = tr - landings.reduce((n, d) => n + d.count, 0);
			const next = (sys?.planets ?? []).filter((p: Json) => !closed(p) && !landings.some((d) => d.planet === p.index)).map((p: Json) => 'p:' + p.index);
			pick(landings.length && (left < 1 || !next.length) ? key(landings[landings.length - 1]) : (next[0] ?? 'w:any'));
		});
	});
	function colonize() {
		o.setDebark(f.id, { count: Math.max(1, Math.min(free, Math.round(count || 1))), ...place(target) });
	}
	const capitalOrBlocked = $derived(v.me.capital && v.me.capital.carrier === f.id);

	// ---- capital ----
	const cap = $derived(v.me.capital && !v.me.capital.fallen ? v.me.capital : null);
	const capPlanned = $derived(o.capital.find((x: Json) => x.fleet_id === f.id));
	const carrying = $derived(!!cap && (cap.carrier === f.id || o.capital.some((x: Json) => x.type === 'load_capital' && x.fleet_id === f.id)));
	const canLoad = $derived(!!cap && cap.star && f.at === cap.star && tr > 0 && !o.capital.some((x: Json) => x.type === 'load_capital'));
	const ownHere = $derived((v.colonies || []).filter((c: Json) => c.star === f.at && c.status === 'own'));
	let landAt = $state(0);

	// ---- sensor buoys ----
	const sizes = $derived<Load>(v.buoys?.sizes ?? {});
	const loadOrder = $derived(o.loads[f.id]);
	const loaded = $derived<Load>(loadOrder && 'aboard' in loadOrder ? loadOrder.aboard : (f.aboard ?? {}));
	const byHand = $derived(loadOrder ? 'aboard' in loadOrder : !!f.by_hand);
	const store = $derived(storeAt(v.colonies || [], f.at));
	const loadable = $derived(bestFirst({ ...store, ...f.aboard }, sizes));
	const kinds = $derived(bestFirst(loaded, sizes));
	const mostAboard = (k: string) => Math.min((store[k] ?? 0) + (f.aboard[k] ?? 0), (loaded[k] ?? 0) + Math.floor((f.buoy_room - spaceOf(loaded, sizes)) / sizes[k]));
	const lays = $derived(o.lays[f.id] ?? []);
	const free_buoys = $derived(countOf(loaded) - lays.reduce((n, l) => n + l.count, 0));
	const given_line = $derived(o.lines[f.id]);
	/** The line it lays: one ordered now, or one it is at. */
	const line = $derived<Json | null>(given_line ?? (f.id in o.moves || given ? null : f.line) ?? null);
	/** Between the stars a fleet takes new orders only with long-range communication (or when it came out of a wormhole and rests). */
	const canLine = $derived(!f.pos || !!f.at || !f.route?.length || v.me.techs.includes('unlimited_ship_communication'));
	const relay = (i: number, x: Partial<Lay>) => o.setLays(f.id, lays.with(i, { ...lays[i], ...x }));
	const reline = async (x: Partial<Line>) => { const why = await o.setLine(f.id, { ...given_line, ...x }); if (why) g.say(why, true); };
	const setAuto = (on: boolean) => o.setLoad(f.id, on ? (f.by_hand ? { auto: true } : null) : { aboard: { ...loaded } });

	// ---- trade ----
	const trader = $derived(isTrader(f));
	/** Stars with a market I may use. */
	const markets = $derived([...g.systems.values()].filter((s: Json) => s.planets.some((p: Json) => p.market)).map((s: Json) => s.name as string).sort());
	const route = $derived<string[] | null>(o.trades[f.id] ?? (f.id in o.moves ? null : f.trade?.stops) ?? null);
	let stops = $state<string[]>(['', '']);
	$effect(() => {
		const now = route, here = f.at, all = markets;
		void f.id;
		untrack(() => {
			const first = now?.[0] ?? (all.includes(here) ? here : (all[0] ?? ''));
			stops = [first, now?.[1] ?? all.find((s) => s !== first) ?? ''];
		});
	});

	async function rename() {
		const name = prompt('New name for this fleet:', f.name);
		if (name === null) return;
		const r = await g.call('rename', { fleet_id: f.id, name });
		if (r.ok) {
			g.say(`Renamed to '${r.name}'.`);
			await g.refreshView();
		} else g.say(errorText(r), true);
	}
</script>

<div class="fo">
	<div class="box">
		{#if f.prize}
			<span class="ok">Takes captured traders to your nearest colony{f.destination ? `, ${placeDest(f.destination)}` : ''}.</span>
			<div class="muted">Aboard: {cargoText(f.prize.cargo) || 'nothing'}{f.prize.money ? `, and ${f.prize.money} EDP` : ''}. Until it is there it takes no orders and no part in battles.</div>
		{:else if jump}
			<span class="ok" data-jump>Goes {jump.near.star === f.at && f.at ? '' : `to ${endText(jump.near)} and `}through {jump.name === 'gate' ? 'the gate' : jump.name} to {jump.far ? endText(jump.far) : 'an unknown place'}{turns > 1 ? ` (${turns} turns)` : ''}.</span>
			{#if jump.closed}<div class="muted">It is closed until turn {jump.closed}. The fleet waits there.</div>{/if}
		{:else if given_line}
			<span class="ok">Lays a line of sensor buoys.</span>
		{:else if going === null && planned !== undefined}
			<span class="ok">Holds where it is.</span>
		{:else if going}
			<span class="ok">Going to {placeDest(going)}{turns ? ` (${turns} turn${turns > 1 ? 's' : ''})` : ''}.</span>
		{:else}
			{#if o.stays(f)}<span class="ok">Stays here until you send it somewhere.</span> <button class="small" onclick={() => o.setStay(f, false)}>Undo</button>
			{:else}<span class="muted">No move order.</span> <button class="small" onclick={() => o.setStay(f, true)}>Stay here</button>{/if}
		{/if}
		{#if changed || given || given_line}<button class="small" onclick={() => o.cancelMove(f.id)}>Undo</button>{/if}
		{#if (going || (jump && !given)) && !given_line}<button class="small" onclick={() => o.moveTo(f.id, null)}>Stop here</button>{/if}
		{#if !f.prize}<div class="muted hint">To move it, tap a star on the map and press <b>Send here</b>{v.me.techs.includes('unlimited_ship_communication') ? ', or long-press (right-click) empty space' : ''}. On a computer, right-click a star.</div>{/if}
	</div>
	<div class="row">
		<button onclick={rename}>Rename</button>
		{#if !f.phantom}<button data-manage onclick={() => (managing = true)}>Manage fleets here…</button>{/if}
	</div>
	{#if f.phantom}
		<div class="box" data-phantom><b>An illusion.</b> <span class="muted">It explores, lands and fights nothing, and ends when it meets enemies who believe in it.</span>
			<label><input type="checkbox" checked={!!o.dispel[f.id]} onchange={(e) => o.setDispel(f.id, e.currentTarget.checked)} /> End it this turn</label></div>
	{/if}

	{#if choices.length && !trader && !f.prize && !f.phantom}
		<div class="box" data-passages>
			<b>Wormholes and gates</b>
			<div class="row">
				<select class="where" bind:value={which} aria-label="Wormhole or gate">{#each choices as w (w.key)}<option value={w.key}>{endText(w.near)}: {wayText(w)}</option>{/each}</select>
				<button disabled={!chosen} onclick={() => { const j = chosen!.jump; g.setOut(f.id, async (fid) => { const why = await o.jump(fid, j); if (fid === f.id) jumpErr = why || ''; else if (why) g.say(why, true); }); }}>Go through</button>
			</div>
			{#if jumpErr}<div class="err" role="alert">{jumpErr}</div>{/if}
		</div>
	{/if}

	{#if f.damage}<details class="box" data-damage><summary><span class="err">{plural(damageLines(f.damage).length, 'damaged ship')}</span></summary>
		{#each damageLines(f.damage) as l, i (i)}<div class="muted">{l}</div>{/each}
		<div class="muted">They are repaired at the end of a turn at a star with a colony of yours.</div></details>{/if}
	{#if boatsText(f.ships)}<div class="muted" data-boats>{boatsText(f.ships)}</div>{/if}
	{#if f.buoy_room && v.buoys && (countOf(f.aboard) || countOf(loaded) || countOf(store) || line)}
		<div class="box" data-lay><b>Sensor buoys</b> <span class="muted">aboard: {loadText(loaded, sizes)}; {spaceOf(loaded, sizes)} of {f.buoy_room} places taken</span>
			{#if line}
				<div class="ok" data-line>Leaves a line {lineText({ ...line, start: line.start ?? line.from })}.{#if !given_line}{' '}{plural(line.spots.length, 'buoy')} to go.{/if}</div>
				{#if given_line}
					<div class="row"><label>One every <input type="number" min="0.5" max="50" step="0.5" value={given_line.every} onchange={(e) => reline({ every: Math.max(0.1, +e.currentTarget.value || 1) })} aria-label="Hexes between buoys" /> hexes</label>
						{#if kinds.length > 1}<label>of <select value={given_line.kind ?? ''} onchange={(e) => reline({ kind: e.currentTarget.value || null })} aria-label="Kind of buoy"><option value="">the best first</option>{#each kinds as k (k)}<option value={k}>{kindText(k)}</option>{/each}</select></label>{/if}</div>
					<div class="muted">{plural(o.previews[f.id]?.spots?.length ?? 0, 'buoy')} of the {countOf(loaded)} loaded, {plural(turns, 'turn')}.{#if o.previews[f.id]?.goal && o.previews[f.id]?.goal !== given_line.to}{' '}Then it flies on to {placeDest(o.previews[f.id].goal)}.{/if}</div>
				{/if}
			{/if}
			{#each lays as l, i (i)}
				<div class="row">Leave <input type="number" min="1" max={l.count + free_buoys} value={l.count} oninput={(e) => relay(i, { count: typed(e, l.count + free_buoys) || 1 })} aria-label="Buoys to leave" />
					{#if kinds.length > 1}<select value={l.kind ?? ''} onchange={(e) => relay(i, { kind: e.currentTarget.value || null })} aria-label="Kind of buoy"><option value="">the best first</option>{#each kinds as k (k)}<option value={k}>{kindText(k)}</option>{/each}</select>{/if}
					{#if going || jump}<input type="range" min="0" max="100" step="5" value={l.share} oninput={(e) => relay(i, { share: +e.currentTarget.value })} aria-label="Where on this turn's way" />{/if}
					<span>{l.share === 0 || !(going || jump) ? 'where the fleet is now' : l.share === 100 ? 'where it is after this turn' : `after ${l.share}% of this turn's way`}</span>
					<button class="small" onclick={() => o.setLays(f.id, lays.toSpliced(i, 1))}>Remove</button></div>
			{/each}
			{#if countOf(loaded)}
				<div class="row">
					{#if canLine}<button onclick={() => { g.openStar(null); g.selectFleet(f.id); g.lining = { fid: f.id, start: null }; }}>{given_line ? 'Point out another line' : 'Lay a line…'}</button>{/if}
					{#if free_buoys > 0 && !given_line}<button onclick={() => o.setLays(f.id, [...lays, { share: 100, count: 1, kind: null }])}>Leave some at one spot</button>{/if}
				</div>
			{/if}
			<label><input type="checkbox" checked={!byHand} onchange={(e) => setAuto(e.currentTarget.checked)} /> Fill up at my colonies</label>
			{#if byHand && !loadable.length}<div class="muted">There are no buoys here.</div>{:else if byHand && (v.colonies || []).some((c: Json) => c.star === f.at && c.status !== 'conquered')}
				{#each loadable as k (k)}
					<div class="row"><label>{kindText(k)} <input type="number" min="0" max={mostAboard(k)} value={loaded[k] ?? 0} oninput={(e) => o.setLoad(f.id, { aboard: { ...loaded, [k]: typed(e, mostAboard(k)) } })} aria-label="Aboard: {kindText(k)}" /></label>
						<span class="muted">{(store[k] ?? 0) + (f.aboard[k] ?? 0) - (loaded[k] ?? 0)} stay in the warehouse</span></div>
				{/each}
			{/if}
		</div>
	{/if}
	{#if f.ships.habitat_ship && !f.phantom}
		<div class="box" data-unfold><label><input type="checkbox" checked={!!o.unfold[f.id]} onchange={(e) => o.setUnfold(f.id, e.currentTarget.checked)} /> <b>Unfold</b> a habitat ship at the star where this fleet is at the end of the turn</label>
			<div class="muted">It becomes a place for 20 million people, one at each star. People can land on it the same turn. Not while enemy warships are there.</div></div>
	{/if}
	{#if trader}
		<div class="box" data-trade>
			<b>Trade</b> <span class="muted">(room for {holdOf(f.ships)})</span>
			{#if route}<div class="ok">Goes to and fro between '{route[0]}' and '{route[1]}'. {#if o.trades[f.id]}<button class="small" onclick={() => o.setTrade(f.id, null)}>Undo</button>{/if}</div>{/if}
			{#if f.trade}<div class="muted">Aboard: {cargoText(f.trade.cargo) || 'nothing'}{f.trade.money ? `, and ${f.trade.money} EDP to bring home` : ''}.</div>{/if}
			{#if markets.length < 2}<div class="muted">You need two stars with colonies: yours, or those of players you have met.</div>
			{:else}
				<div class="row">
					{#each [0, 1] as i (i)}<label>{i ? 'and' : 'Between'} <select bind:value={stops[i]} aria-label={i ? 'Second star of the route' : 'First star of the route'}>{#each markets as s (s)}<option>{s}</option>{/each}</select></label>{/each}
					<button onclick={() => o.setTrade(f.id, [...stops])} disabled={!stops[0] || !stops[1] || stops[0] === stops[1]}>{route ? 'Change route' : 'Start trading'}</button>
				</div>
				{#each [...new Set(stops)].filter(Boolean) as s (s)}
					{#each g.systems.get(s)?.planets.filter((p: Json) => p.market) ?? [] as p (p.index)}<div class="muted">{s} planet {p.index + 1} {marketText(p.market)}</div>{/each}
				{/each}
			{/if}
			<div class="muted">Traders go only to stars you have explored or been told about. They go on by themselves until you send them somewhere or stop them. They sell what they bring, and take what brings the most at the other star.</div>
		</div>
	{/if}

	{#if tr && !capitalOrBlocked}
		<div class="box" data-colonize>
			<b>Colonize</b> <span class="muted">({plural(carriers, 'transport')}, {f.loads ? `${tr} million colonists: ${each}` : '1 million colonists each'})</span>
			{#if !f.at}
				<div class="muted">Colonists land only when the fleet is at a star.</div>
			{:else}
				<div class="row">
					<label>Colonists <input type="number" min="1" max={free} bind:value={count} style="width:4em" /></label>
					<select class="where" bind:value={() => target, pick} aria-label="Where to land">
						{#each sys?.planets || [] as p (p.index)}
							<option value={'p:' + p.index} disabled={closed(p)}>
								Planet {p.index + 1}: {PLANET[p.type]}, {p.capacity}M{p.colony ? (p.colony.owner === v.me.id ? ' (yours)' : ' (taken)') : ''}
							</option>
						{/each}
						{#if newHome}<option value="w:habitat">The new habitat, once it is unfolded</option>{/if}
						<option value="w:terran">Best terran found</option>
						<option value="w:sub_terran">Best terran or sub-terran</option>
						<option value="w:any">Best of any kind</option>
					</select>
					<button onclick={colonize} disabled={!free}>{deb ? 'Change' : 'Colonize'}</button>
				</div>
				{#if picked}<div class="muted" data-testid="planet-detail">Planet {picked.index + 1}: {planetText(picked)}{picked.colony && picked.colony.owner !== v.me.id ? ` · held by ${g.words!.sideName(picked.colony.owner)}` : ''}{picked.type === 'barren' && !f.ships.transport_cet ? ' · needs newer transports' : ''}</div>{/if}
				<div class="muted">Landing happens at the end of the turn, after exploration and combat, and only if the fleet is at the star then.{going ? ' This fleet has a move order, so it must arrive this turn.' : ''}</div>
			{/if}
			{#each landings as d (key(d))}
				<div class="ok">Planned: land {d.count} on {d.planet != null ? 'planet ' + (d.planet + 1) : d.want === 'habitat' ? 'the new habitat' : 'the best ' + (d.want || '').replace('_', '-') + ' planet found'}
					<button class="small" onclick={() => o.setDebark(f.id, { ...d, count: 0 })}>Cancel</button></div>
			{/each}
			{#if f.at && landings.length}
				<div class="muted">{free && !deb ? `${f.loads ? `${free} million people` : plural(free, 'transport')} left: you can land on another planet too.` : !free ? (f.loads ? 'Everybody aboard' : 'Every transport') + ' has a landing. Change or cancel one to land here.' : ''}</div>
			{/if}
		</div>
	{/if}

	{#if cap && (canLoad || carrying || capPlanned)}
		<div class="box">
			{#if carrying}
				<span class="ok">This fleet carries your capital.</span>
				{#if ownHere.length}
					<div class="row">Land it at <select bind:value={landAt} aria-label="Planet for the capital">{#each ownHere as c (c.planet)}<option value={c.planet}>planet {c.planet + 1} ({c.population} million)</option>{/each}</select>
						<button onclick={() => o.landCapital(f.id, landAt || ownHere[0].planet)}>Land the capital</button></div>
				{:else}<div class="muted">Bring it to a star with one of your colonies to land it.</div>{/if}
			{:else if canLoad}
				<button onclick={() => o.loadCapital(f.id)}>Load the capital onto this fleet</button>
				<div class="muted">While it travels only this fleet takes new orders, unless you have Unlimited Ship Communication; lose this fleet and your empire falls.</div>
			{/if}
			{#if capPlanned}<div class="ok">{capPlanned.type === 'load_capital' ? 'Loading' : 'Landing at planet ' + (capPlanned.planet + 1)} planned <button class="small" onclick={() => o.cancelCapital(f.id)}>Cancel</button></div>{/if}
		</div>
	{/if}
	{@render extra?.(f)}
</div>

{#if managing}<ManageFleets {g} fleetId={f.id} onclose={() => (managing = false)} />{/if}

<style>
	.fo { padding: 0 8px 8px; }
	.row { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; margin: 6px 0; }
	.hint { font-size: 0.9em; margin-top: 3px; }
	.small { padding: 2px 8px; font-size: 0.88em; margin-left: 4px; }
	select { max-width: 100%; }
	.where { flex: 1 1 100%; min-width: 0; order: -1; }
</style>
