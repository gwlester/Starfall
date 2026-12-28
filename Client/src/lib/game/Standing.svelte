<script lang="ts">
	// Standing orders: what fleets do when they meet enemies. For the empire, or (with `fleet`) overrides for one fleet,
	// where each choice can also be "as the empire". Saved with the turn's orders.
	import type { Json } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';
	import { CLOAK, DEFENSE, FLEE, OFFENSE, PRIZES, SIGNALS, TARGET_TEXT, VISITORS, standingSummary } from './text.ts';

	let { g, fleet }: { g: Game; fleet?: Json } = $props();
	const o = $derived(g.orders);
	const empire = $derived({ ...g.view.me.standing, ...(o.standing || {}) });
	/** A fleet's overrides: the server's, changed by this turn's orders ("default" clears one). */
	const over = $derived.by(() => {
		if (!fleet) return {};
		const x: Json = { ...(fleet.standing || {}) };
		for (const [k, v] of Object.entries(o.fstand[fleet.id] || {})) if (v === 'default') delete x[k]; else x[k] = v;
		return x;
	});
	const cur = $derived(fleet ? over : empire);

	// the form, filled from the current orders
	let T = $state(''), W = $state(''), WN = $state(3), C = $state(''), CN = $state(2), F = $state(false), V = $state('welcome'), Q = $state(false), P = $state('default'), S = $state('default'), K = $state('default'), G = $state('as_is'), H = $state('default'), O = $state('default');
	let D = $state('any'), B = $state('enough');
	/** Combat by points (games begun before it have a table of hits). */
	const byPoints = $derived('offense' in empire);
	const trading = $derived(!!g.view.game?.options?.optional_rules?.includes('L_trade'));
	const flight = $derived(trading || !!g.view.game?.options?.optional_rules?.includes('N_ship_speeds'));
	const cloaks = $derived(!!g.view.me.techs?.includes('cloaking_device') && (!fleet || !!fleet.cloak));
	const signals = $derived(!!g.view.me.techs?.includes('false_signals'));
	const course = $derived(!!fleet && !!g.view.me.techs?.includes('false_course'));
	const names = $derived([...g.stars.keys()].sort((a, b) => a.localeCompare(b)));
	const bio = $derived(!!g.view.game?.options?.bioweapons);
	$effect(() => {
		const st = cur, w = st.withdraw, c = st.colony_attack;
		T = st.targeting || 'default';
		B = st.offense || (fleet ? 'default' : 'enough');
		D = st.defense || (fleet ? 'default' : 'any');
		W = w ? w.mode : 'default';
		WN = w ? (w.mode === 'rounds' ? w.n : w.ratio || 3) : 3;
		C = c ? (!c.attack ? 'no' : c.stop_after ? 'stop' : 'yes') : 'default';
		CN = c?.stop_after || 2;
		P = st.prizes || (fleet ? 'default' : 'fire');
		S = st.flee || (fleet ? 'default' : 'together');
		K = st.cloak || (fleet ? 'default' : 'off');
		G = st.signals || (fleet ? 'default' : 'as_is');
		H = st.course || 'default';
		O = st.origin || 'default';
		F = !!empire.destroy_factories;
		V = empire.visitors || 'welcome';
		Q = !!empire.quarantine;
	});

	function read(): Json {
		const x: Json = {};
		x.targeting = T;
		if (byPoints) { x.offense = B; x.defense = D; }
		x.withdraw = W === 'default' ? 'default' : W === 'never' ? { mode: 'never' } : W === 'rounds' ? { mode: 'rounds', n: Math.max(1, Math.round(WN)) } : { mode: 'ratio', ratio: WN > 0 ? WN : 3 };
		x.colony_attack = C === 'default' ? 'default' : C === 'no' ? { attack: false, stop_after: null } : { attack: true, stop_after: C === 'stop' ? Math.max(1, Math.round(CN)) : null };
		if (trading) x.prizes = P;
		if (flight) x.flee = S;
		if (cloaks) x.cloak = K;
		if (signals) x.signals = G;
		if (course) { x.course = H; x.origin = O; }
		return x;
	}
	function save() {
		const x = read();
		if (fleet) {
			const had = fleet.standing || {};
			for (const k of Object.keys(x)) if (x[k] === 'default' && !(k in had)) delete x[k]; // nothing to clear
			o.setStanding(x, fleet.id);
			g.say(`Standing orders for '${fleet.name}' changed.`);
		} else {
			o.setStanding({ ...x, destroy_factories: F, ...(bio ? { visitors: V, quarantine: Q } : {}) });
			g.say('Standing orders changed.');
		}
	}
	const summary = $derived(fleet && !Object.keys(over).length ? `as the empire (${standingSummary(empire)})` : standingSummary(cur));
</script>

{#snippet fields()}
	<div class="row"><label>In battle <select bind:value={T}>
		{#if fleet}<option value="default">as the empire</option>{/if}
		{#each Object.entries(TARGET_TEXT) as [k, t] (k)}<option value={k}>{t}</option>{/each}
	</select></label></div>
	{#if byPoints}
		<div class="row"><label>Each warship's offense <select bind:value={B}>
			{#if fleet}<option value="default">as the empire</option>{/if}
			{#each Object.entries(OFFENSE) as [k, t] (k)}<option value={k}>{t}</option>{/each}
		</select></label></div>
		<div class="row"><label>Each warship's defense <select bind:value={D}>
			{#if fleet}<option value="default">as the empire</option>{/if}
			{#each Object.entries(DEFENSE) as [k, t] (k)}<option value={k}>{t}</option>{/each}
		</select></label></div>
	{/if}
	<div class="row"><label>Withdraw <select bind:value={W}>
		{#if fleet}<option value="default">as the empire</option>{/if}
		<option value="never">never</option><option value="rounds">after N rounds</option><option value="ratio">when outgunned N to 1</option>
	</select></label>
		{#if W === 'rounds' || W === 'ratio'}<label>N <input type="number" min="1" step="0.5" bind:value={WN} style="width:4em" /></label>{/if}</div>
	<div class="row"><label>Colonies <select bind:value={C}>
		{#if fleet}<option value="default">as the empire</option>{/if}
		<option value="yes">attack until they fall</option><option value="stop">attack, call off after N rounds</option><option value="no">do not attack</option>
	</select></label>
		{#if C === 'stop'}<label>N <input type="number" min="1" bind:value={CN} style="width:4em" /></label>{/if}</div>
	{#if trading}
		<div class="row"><label>Enemy traders <select bind:value={P}>
			{#if fleet}<option value="default">as the empire</option>{/if}
			{#each Object.entries(PRIZES) as [k, t] (k)}<option value={k}>{t}</option>{/each}
		</select></label></div>
	{/if}
	{#if flight}
		<div class="row"><label>{trading ? 'Traders and transports' : 'Transports'} when outnumbered <select bind:value={S}>
			{#if fleet}<option value="default">as the empire</option>{/if}
			{#each Object.entries(FLEE) as [k, t] (k)}<option value={k}>{t}</option>{/each}
		</select></label></div>
	{/if}
	{#if cloaks}
		<div class="row"><label>Cloaking <select bind:value={K}>
			{#if fleet}<option value="default">as the empire</option>{/if}
			{#each Object.entries(CLOAK) as [k, t] (k)}<option value={k}>{t}</option>{/each}
		</select></label></div>
		<div class="muted">A cloaked fleet does not fight, hold a colony or count for points.</div>
	{/if}
	{#if signals}
		<div class="row"><label>To others, {fleet ? 'this fleet' : 'your fleets'} <select bind:value={G}>
			{#if fleet}<option value="default">as the empire</option>{/if}
			{#each Object.entries(SIGNALS) as [k, t] (k)}<option value={k}>{fleet ? t.replace('look', 'looks').replace('they are', 'it is') : t}</option>{/each}
		</select></label></div>
	{/if}
	{#if course}
		<div class="row"><label>Forecasts of others show it going to <select bind:value={H}>
			<option value="default">a star they cannot tell</option>
			{#each names as n (n)}<option value={n}>{n}</option>{/each}
		</select></label></div>
		<div class="row"><label>Forecasts of others show it coming from <select bind:value={O}>
			<option value="default">a star they cannot tell</option>
			{#each names as n (n)}<option value={n}>{n}</option>{/each}
		</select></label></div>
	{/if}
{/snippet}

{#if fleet}
	<details class="box" data-fleet-standing>
		<summary>This fleet's standing orders: <span class="muted">{summary}</span></summary>
		{@render fields()}
		<button data-standing-use onclick={save}>Use for this fleet</button>
	</details>
{:else}
	<p class="muted">What all your fleets do when they meet enemies, unless a fleet has its own (select the fleet). Now: {summary}.</p>
	{@render fields()}
	<div class="row"><label><input type="checkbox" bind:checked={F} /> Destroy my own factories when an attacked colony has lost half its missile bases</label></div>
	{#if bio}
		<div class="row"><label>Scouts of others at my colonies <select bind:value={V}>{#each Object.entries(VISITORS) as [k, t] (k)}<option value={k}>{t}</option>{/each}</select></label></div>
		<div class="muted">Scouts and colony ships that may land trade star charts with your colony: you learn where they have been, they learn where the ship that founded the colony had been. Where landing is forbidden there is no trade, and nobody can release a plague unless they have a warship there. Only missile bases can shoot.</div>
		<div class="row"><label><input type="checkbox" bind:checked={Q} /> Quarantine: my fleets do not leave a colony that has the plague</label></div>
	{/if}
	<button data-standing-use onclick={save}>Use these orders</button>
{/if}

<style>
	.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 5px 0; }
	select { max-width: 100%; }
</style>
