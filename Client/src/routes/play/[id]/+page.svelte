<script lang="ts">
	// The game screen (R40-3): on phones a full-screen map with a bottom sheet of tabs; on desktops the map with a sidebar.
	import { onDestroy, onMount, untrack } from 'svelte';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { pref } from '#lib/session.ts';
	import { Game } from '#lib/game/game.svelte.ts';
	import MapView from '#lib/game/MapView.svelte';
	import StarCard from '#lib/game/StarCard.svelte';
	import Passages from '#lib/game/Passages.svelte';
	import Fleets from '#lib/game/panels/Fleets.svelte';
	import Colonies from '#lib/game/panels/Colonies.svelte';
	import Research from '#lib/game/panels/Research.svelte';
	import History from '#lib/game/panels/History.svelte';
	import LoadBoats from '#lib/game/LoadBoats.svelte';
	import TurnReport from '#lib/game/TurnReport.svelte';
	import Score from '#lib/game/panels/Score.svelte';
	import Players from '#lib/game/panels/Players.svelte';
	import Stars from '#lib/game/panels/Stars.svelte';
	import EndScreen from '#lib/game/panels/EndScreen.svelte';
	import FleetOrders from '#lib/game/FleetOrders.svelte';
	import Fold from '#lib/game/Fold.svelte';
	import Production from '#lib/game/Production.svelte';
	import Opening from '#lib/game/Opening.svelte';
	import { keptPlans, plansFrom, planSummary } from '#lib/game/production.ts';
	import Chat from '#lib/game/panels/Chat.svelte';
	import ManageFleets from '#lib/game/ManageFleets.svelte';
	import Standing from '#lib/game/Standing.svelte';
	import Feedback from '#lib/game/Feedback.svelte';
	import HelpDialog from '#lib/game/HelpDialog.svelte';
	import SettingsDialog from '#lib/game/SettingsDialog.svelte';
	import { clock, tick } from '#lib/clock.svelte.ts';
	import { timeLeft } from '#lib/lobby.ts';
	import Tutorial from '#lib/game/Tutorial.svelte';
	import { app } from '#lib/app.svelte.ts';
	import { api } from '#lib/api.ts';
	import Banner from '#lib/components/Banner.svelte';
	import { errorText } from '#lib/api.ts';
	import type { Json } from '#lib/api.ts';
	import type { Pt } from '#lib/game/geo.ts';

	const g = new Game(page.params.id!);
	onMount(() => {
		tick();
		g.start().then(() => {
			const m = /star=([A-Za-z]+)/.exec(location.hash); // e.g. #star=Canis opens that card
			if (m && g.star(m[1])) g.openStar(m[1]);
		}).catch((e: Error) => (g.error = String(e.message || e)));
	});
	onDestroy(() => g.stop());

	const ALL_TABS = [['fleets', 'Fleets'], ['colonies', 'Colonies'], ['stars', 'Stars'], ['research', 'Research'], ['chat', 'Chat'], ['history', 'History'], ['more', 'More']] as const;
	const TABS = $derived(app.guest ? ALL_TABS.filter(([id]) => id !== 'chat') : ALL_TABS);      // a guest has no one to talk to
	type Tab = (typeof ALL_TABS)[number][0];
	let tab = $state<Tab>((pref('gameTab') as Tab) || 'fleets');
	const pick = (t: Tab) => {
		tab = t;
		pref('gameTab', t);
		if (!wide && sheet === 'min') sheet = 'half';
	};

	let innerWidth = $state(1000);
	const wide = $derived(innerWidth >= 900);
	/** The phone's sheet: just the tabs, half the screen, or most of it. */
	let sheet = $state<'min' | 'half' | 'full'>('half');
	let sheetH = $state(0);
	let mapView: MapView | undefined = $state();

	const v = $derived(g.view);
	const G = $derived(v?.game || {});
	const status = $derived.by(() => {
		if (!v || !g.words) return '';
		const wait = G.ready ? ` · turn ended, waiting for ${(G.waiting || []).map((p: string) => g.words!.sideName(p)).join(', ') || 'the others'}` : '';
		return `${g.words.sideName(v.me.id)} · Turn ${v.turn}${v.limits?.turns ? ' of ' + v.limits.turns : ''}${v.phase === 'finished' ? ' (game over)' : ''} · speed ${v.me.speed} · range ${v.me.range ?? 'unlimited'}${wait}`;
	});
	const realTime = $derived(!!G.settings?.deadline_minutes);
	const left = $derived(G.deadline && v?.phase !== 'finished' ? timeLeft(G.deadline, realTime, clock.now) : '');
	let reloadedFor = 0;
	$effect(() => {        // the time ran out: the server plays the turn within a few seconds; then show the new turn
		const d = G.deadline;
		if (d && clock.now > d + 3 && reloadedFor !== d && v?.phase !== 'finished') {
			reloadedFor = d;
			const t = v?.turn;
			g.load(true).then(() => { if (g.view && g.view.turn !== t) g.say(`Time is up. It is now turn ${g.view.turn}.`); });
		}
	});
	// The fleet list shows just what its filter says. The open fleet closes when it no longer fits (it got its order, or another
	// filter was chosen); a fleet picked elsewhere, as on the map, that does not fit turns the filter off.
	let open: string | null = null;
	$effect(() => {
		const f = g.selected ? g.mine.find((x: Json) => x.id === g.selected) : null;
		if (f && !g.fitsFilter(f)) {
			if (open === f.id) g.selectFleet(null);
			else g.fleetFilter = 'all';
		}
		open = f?.id ?? null;
	});
	let showSettings = $state(false);
	const canEnd = $derived(!!v && !v.me.left && v.phase !== 'finished' && v.phase !== 'opening');

	/** Right-click or long-press on the map: send the selected fleet there. */
	async function sendTo(dest: string | Pt) {
		if (!g.selected) return g.say('Select one of your fleets first (tap it on the map or in Fleets).', true);
		const f = g.words!.fleetOf(g.selected), go = async (fid: string) => {
			const err = await g.orders.moveTo(fid, dest);
			if (err) g.say(err, true);
			else g.say(`Fleet '${f.name}' is going to ${typeof dest === 'string' ? `'${dest}'` : 'that point'}.`);
		};
		if (dest === f.at) await go(f.id);
		else g.setOut(f.id, go);
	}
	// production: a banner while a production phase is due, and the dialog opens by itself once per production turn
	let producing = $state(false);
	const P = $derived(v?.production?.colonies?.length && !v.me.left && v.phase !== 'finished' ? v.production : null);
	const plans = $derived(P?.submitted ? plansFrom(P) : null);
	// a plan that was not submitted yet is kept on this device, for this player
	let wrote = $state<{ key: string; text: string | null } | null>(null);
	const keepKey = $derived(`prodPlan:${g.id}:${v?.me.id}`), kept = $derived(wrote?.key === keepKey ? wrote.text : pref(keepKey));
	const unsent = $derived(P && kept ? keptPlans(P, kept) : null);
	function keep(text: string | null) {
		wrote = { key: keepKey, text };
		try { pref(keepKey, text); } catch { /* no room: kept until the page is left */ }
	}
	$effect(() => {
		if (P && !P.submitted && !G.tutorial && g.reported === v!.turn && !g.news.length && pref('prodOpened:' + g.id) !== String(P.production_turn)) {   // in a lesson the coach says when
			pref('prodOpened:' + g.id, String(P.production_turn));
			producing = true;
		}
	});
	// on a phone the panels make room while the player looks at the map
	$effect(() => {
		if (!g.peek || wide) return;
		const was = untrack(() => sheet);
		sheet = 'min';
		return () => { sheet = was; };
	});
	let feedback = $state(false), help = $state(false);
	async function resign() {
		const pol = ({ ai: 'an AI takes over your empire', freeze: 'your empire is frozen where it is', remove: 'your empire is removed from the game' } as Record<string, string>)[G.kicked_policy] || "the game's rule for leaving players applies";
		if (!confirm(`Resign from this game? You stop playing, and ${pol}.`)) return;
		const r = await g.call('resign', { confirm: true });
		await g.load();
		g.say(r.ok ? 'You have resigned.' : errorText(r), !r.ok);
	}
	const SAVE: Record<string, string> = { saved: 'Orders saved', saving: 'Saving…', waiting: 'Saving…', offline: 'Offline: orders wait on this device', error: 'Orders not saved' };

	async function endTurn() {
		if (g.ending) return;
		if (g.peek || (producing && v.production)) return g.say('The production window is still open: go back to it and submit or close it first.', true);
		const P = v.production;
		// nothing done this turn although something could be: a slip of the finger, or a second click?
		const quiet = !G.ready && !G.tutorial && !P?.submitted && !g.orders.list().length, idle = quiet ? g.words!.idle(g.fleets, g.orders).length : 0;
		const none = idle ? `You have given no orders this turn, and ${idle} fleet${idle > 1 ? 's' : ''} could take some. ` : '';
		if (P?.colonies.length && !P.submitted) {
			if (!confirm(`${none}${unsent ? 'The production you saved is not submitted, so it will not count. ' : ''}You have not submitted production for ${P.colonies.length} colon${P.colonies.length > 1 ? 'ies' : 'y'} that produce this turn. Unspent EDP goes to each colony's most recent research, or is lost. End the turn anyway?`)) return;
		} else if (P?.submitted && unsent) {
			if (!confirm('You changed your production after submitting it, and did not submit the changes. What you submitted before counts. End the turn anyway?')) return;
		} else if (none && !confirm(`${none}Are you sure you want to end the turn without giving orders?`)) return;
		await g.endTurn();
	}
	async function restartTutorial() {
		if (!confirm('Start the tutorial again from the beginning?')) return;
		const r = await api('/api/tutorial', { restart: true, lesson: G.tutorial.lesson });
		if (r.ok) location.replace(resolve('/play/[id]', { id: r.id }));     // a fresh page: a new game
	}
	async function forceTurn() {
		if (!confirm('Resolve this turn now, without waiting for the other players?')) return;
		await g.forceTurn();
	}

	// drag the sheet's handle up or down on a phone
	let dragY: number | null = null;
	function handleDown(e: PointerEvent) {
		dragY = e.clientY;
		(e.currentTarget as Element).setPointerCapture(e.pointerId);
	}
	function handleUp(e: PointerEvent) {
		if (dragY == null) return;
		const d = e.clientY - dragY;
		dragY = null;
		const order = ['min', 'half', 'full'] as const, i = order.indexOf(sheet);
		if (Math.abs(d) < 8) sheet = sheet === 'min' ? 'half' : sheet === 'half' ? 'full' : 'half';
		else sheet = order[Math.max(0, Math.min(2, i + (d < 0 ? 1 : -1)))];
	}
</script>

<svelte:window bind:innerWidth />
{#if producing && P}{#key P.production_turn}<Production {g} {kept} onkeep={keep} onclose={() => (producing = false)} />{/key}{/if}
{#if v?.opening && !v.me.left}<Opening {g} />{/if}
{#if feedback}<Feedback {g} onclose={() => (feedback = false)} />{/if}
{#if help}<HelpDialog {g} onclose={() => (help = false)} />{/if}
{#if g.managing && v}<ManageFleets {g} fleetId={g.managing} onclose={() => (g.managing = null)} />{/if}
{#if g.leaving}<LoadBoats {g} />{/if}
{#if g.news.length}<TurnReport {g} />{/if}
{#if showSettings}<SettingsDialog {g} onclose={() => (showSettings = false)} />{/if}
<svelte:head><title>Sun Barons · {G.name || 'game'}</title></svelte:head>

<div class={["game", { wide }]}>
	<div class="bar">
		<a href={resolve('/')} title="Back to your games">← Games</a>
		<b class="name">{G.name || ''}</b>
		<span class="muted status" data-testid="status">{status}</span>
		{#if left}<span class={['left', { due: G.deadline - clock.now < (realTime ? 30 : 3600) }]} data-testid="time-left" title={`Time left in this turn (until ${new Date(G.deadline * 1000).toLocaleString()})`}>⏱ {left}</span>{/if}
		<span class="sp"></span>
		<button class="help" onclick={() => (showSettings = true)} title="Game settings" aria-label="Game settings">⚙</button>
		<button class="help" onclick={() => (help = true)} title="How to play" aria-label="Help">?</button>
		{#if G.notices}<a href={resolve('/')} title="Announcements waiting in the lobby">📣 {G.notices}</a>{/if}
		{#if v && canEnd}<span class={['save', g.orders.status]} data-testid="save" title={g.orders.errors.join('; ')}>{SAVE[g.orders.status]}</span>{/if}
		{#if G.can_force && v?.phase !== 'finished'}<button onclick={forceTurn} title="Dev server: resolve the turn now without waiting for the others">Force turn</button>{/if}
		<button class="primary" data-end disabled={!canEnd || g.ending} onclick={endTurn}>{G.ready ? 'Turn ended' : 'End turn'}</button>
	</div>
	<Banner />
	{#if g.orders.status === 'error'}<div class="msg err" role="alert">Your last change was not saved: {g.orders.errors.join('; ')}</div>{/if}
	{#if g.msg}<div class={["msg", { err: g.msgBad }]} role="status">{g.msg} <button class="x" aria-label="Dismiss" onclick={() => g.say('')}>✕</button></div>{/if}
	{#if g.error}
		<main><p class="err">{g.error}</p><p><a href={resolve('/')}>Back to your games</a></p></main>
	{:else if !v}
		<main><p class="muted">Loading the game…</p></main>
	{:else}
		<div class="main">
			<div class="mapArea">
				<MapView bind:this={mapView} {g} inset={wide ? 0 : sheetH} onsend={sendTo}>
					{#snippet card()}{#if g.starSel}<StarCard {g} name={g.starSel} />{:else if g.spotSel}<div class="spot" data-spot><button class="x" aria-label="Close" onclick={() => g.openSpot(null)}>✕</button><Passages {g} pos={g.spotSel} /></div>{/if}{/snippet}
				</MapView>
				{#if G.tutorial}<Tutorial {g} {tab} />{/if}
			</div>
			<aside class="sheet {sheet}" bind:clientHeight={sheetH} aria-label="Game panels">
				{#if !wide}<div class="handle" role="separator" aria-label="Drag to resize" onpointerdown={handleDown} onpointerup={handleUp}><span></span></div>{/if}
				<div class="tabs" role="tablist">
					{#each TABS as [id, label] (id)}
						<button role="tab" data-tab={id} aria-selected={tab === id} class={{ on: tab === id }} onclick={() => pick(id)}>{label}{#if id === 'chat' && g.chat?.unread && tab !== 'chat'} <span class="badge" aria-label="{g.chat.unread} unread">{g.chat.unread}</span>{/if}</button>
					{/each}
				</div>
				<div class="content" role="tabpanel">
					{#if v.me.left}
						<div class="box err">You {v.me.left === 'resigned' ? 'resigned from' : 'were removed from (missed the time limit)'} this game.
							{v.me.ai_level ? `An AI (${v.me.ai_level}) plays your empire now.` : v.me.status === 'kicked' ? 'Your empire is frozen or removed.' : ''}
							You can still look around; the game's creator may let you back in if the game allows it.</div>
					{/if}
					{#if v.phase === 'finished'}<EndScreen {g} />{/if}
					{#if P}
						<div class="box" data-testid="production">
							<b>{P.colonies.length} {P.colonies.length > 1 ? 'colonies produce' : 'colony produces'}</b> at the end of this turn:
							{#if P.submitted}<span class="ok">submitted; you can change it until the turn ends</span>
								{#each P.colonies as c (c.star + c.planet)}<div class="muted">{planSummary(P, plans!, c)}</div>{/each}
								{#if unsent}<div class="err">Your later changes are saved, but not submitted.</div>{/if}
							{:else if unsent}<span class="err">saved, but not submitted yet</span>
								{#each P.colonies as c (c.star + c.planet)}<div class="muted">{planSummary(P, unsent, c)}</div>{/each}
							{:else}<span class="err">not submitted yet</span>{/if}
							<div><button onclick={() => { producing = true; g.peek = false; g.ping = null; }}>{unsent ? 'Continue' : P.submitted ? 'Change' : 'Open'} production…</button></div>
						</div>
					{/if}
					{#if tab === 'fleets'}
						<Fleets {g}>
							{#snippet selectedExtra(f: Json)}{#if !v.me.left && v.phase !== 'finished'}<FleetOrders {g} {f}>{#snippet extra(f: Json)}<Standing {g} fleet={f} />{/snippet}</FleetOrders>{/if}{/snippet}
						</Fleets>
					{:else if tab === 'colonies'}<Colonies {g} />
					{:else if tab === 'stars'}<Stars {g} />
					{:else if tab === 'research'}<Research {g} />
					{:else if tab === 'chat'}<Chat {g} />
					{:else if tab === 'history'}<History {g} />
					{:else}
						<Fold {g} id="more:score">{#snippet line()}<h3>Score</h3>{/snippet}<Score {g} /></Fold>
						{#if canEnd}<Fold {g} id="more:standing">{#snippet line()}<h3>Standing orders</h3>{/snippet}<Standing {g} /></Fold>{/if}
						<Fold {g} id="more:players">{#snippet line()}<h3>Players</h3>{/snippet}<Players {g} /></Fold>
						<Fold {g} id="more:game">{#snippet line()}<h3>This game</h3>{/snippet}
							<div class="row">
								{#if !app.guest}<button onclick={() => (feedback = true)}>Feedback…</button>{/if}
								{#if G.tutorial}<button onclick={restartTutorial}>Restart the tutorial</button>{/if}
								{#if !v.me.left && v.phase !== 'finished'}<button onclick={resign}>Resign…</button>{/if}
							</div>
						</Fold>
					{/if}
				</div>
			</aside>
		</div>
	{/if}
</div>

<style>
	.spot { padding: 6px 34px 8px 10px; position: relative; font-size: 0.93em; }
	.spot .x { position: absolute; right: 4px; top: 3px; padding: 2px 7px; background: none; border: 0; color: var(--muted); }
	.game { position: fixed; inset: 0; display: flex; flex-direction: column; background: var(--bg); }
	.bar { display: flex; gap: 8px; align-items: center; padding: 6px 10px; border-bottom: 1px solid var(--border); flex-wrap: wrap; background: var(--panel); }
	.bar .status { font-size: 0.9em; }
	.left { font-variant-numeric: tabular-nums; white-space: nowrap; }
	.help { width: 2em; height: 2em; padding: 0; border-radius: 50%; font-weight: 700; }
	.sp { flex: 1; }
	.badge { background: var(--accent); color: var(--bg); border-radius: 9px; padding: 0 6px; font-size: 0.8em; }
	.row { display: flex; gap: 6px; flex-wrap: wrap; }
	.save { font-size: 0.85em; color: var(--muted); }
	.save.saved::before { content: '✓ '; color: var(--ok); }
	.save.offline, .save.error { color: var(--err); }
	.msg { padding: 5px 34px 5px 10px; border-bottom: 1px solid var(--border); position: relative; background: var(--panel); }
	.msg .x { position: absolute; right: 4px; top: 2px; background: none; border: 0; color: var(--muted); }
	main { padding: 16px; }
	.main { flex: 1; position: relative; display: flex; min-height: 0; }
	.mapArea { flex: 1; min-width: 0; }
	.sheet { background: var(--panel); display: flex; flex-direction: column; min-height: 0; }
	.tabs { display: flex; flex-wrap: wrap; border-bottom: 1px solid var(--border); flex-shrink: 0; }   /* wraps rather than hide a tab */
	.tabs button { flex: 1; background: none; border: 0; border-bottom: 2px solid transparent; border-radius: 0; color: var(--muted); padding: 8px 4px; font-size: 0.93em; white-space: nowrap; }
	.tabs button.on { color: var(--text); border-bottom-color: var(--accent); }
	.content { overflow-y: auto; padding: 8px 10px 16px; flex: 1; min-height: 0; }
	.content :global(h3) { margin: 12px 0 4px; }
	.content :global(h3:first-child) { margin-top: 4px; }
	/* phone: a bottom sheet over the map */
	.game:not(.wide) .sheet { position: absolute; left: 0; right: 0; bottom: 0; border-top: 1px solid var(--border); border-radius: 12px 12px 0 0;
		box-shadow: 0 -4px 18px #0006; transition: height 0.18s ease; padding-bottom: env(safe-area-inset-bottom); }
	.game:not(.wide) .sheet.min { height: 76px; }
	.game:not(.wide) .sheet.half { height: 45%; }
	.game:not(.wide) .sheet.full { height: 88%; }
	.handle { display: flex; justify-content: center; padding: 7px 0 5px; cursor: ns-resize; touch-action: none; flex-shrink: 0; }
	.handle span { width: 44px; height: 5px; border-radius: 3px; background: var(--border); }
	/* desktop: a sidebar */
	.wide .sheet { width: 380px; border-left: 1px solid var(--border); }
</style>
