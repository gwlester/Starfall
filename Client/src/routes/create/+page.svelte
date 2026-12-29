<script lang="ts">
	// Create a game: seats, who plays what, how it ends, optional rules, and the look (art set) players see.
	// It can begin as a copy of another game (?copy=<id>) or from a template (?template=<name>), and changes a template (?edit=<name>), both in the shape of what it sends.
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { api, errorText, type Json } from '#lib/api.ts';
	import { page } from '$app/state';
	import PlayerPicker from '#lib/components/PlayerPicker.svelte';
	import PlayerSearch from '#lib/components/PlayerSearch.svelte';
	import DescriptionEditor from '#lib/components/DescriptionEditor.svelte';
	import { app } from '#lib/app.svelte.ts';
	import { ART_SETS } from '#lib/art/sets.js';
	import IdentPicker from '#lib/components/IdentPicker.svelte';
	import type { Ident } from '#lib/lobby.ts';
	import { terranGoal, terranText } from '#lib/lobby.ts';
	import * as mapgen from '#lib/maps/mapgen.ts';

	let O = $state<Json | null>(null);
	let err = $state(''), busy = $state(false);
	onMount(async () => {
		const [o, t] = await Promise.all([api('/api/options'), api('/api/me/templates').catch(() => ({}) as Json)]);
		templates = t.templates || [];
		const from = page.url.searchParams.get('copy');
		const r = from ? await api(`/api/games/${from}/copy`) : null;
		O = o;
		if (r?.form) { fill(r.form); note = `The settings${r.form.invited ? ' and players' : ''} of '${r.form.name.replace(/ \(copy\)$/, '')}' are filled in. Change what you like.`; }
		else if (r) err = errorText(r);
		const wanted = page.url.searchParams.get('template') ?? editing;
		gone = !!editing && !templates.some((x) => x.name === editing);
		if (wanted && templates.some((x) => x.name === wanted)) { using = wanted; useTemplate(); }
		else if (wanted) note = `You have no template '${wanted}'.`;
	});

	const editing = $derived(page.url.searchParams.get('edit'));          // a template to change: no game is created then
	let gone = $state(false);
	let templates = $state<{ name: string; form: Json }[]>([]), using = $state(''), tName = $state(''), tMsg = $state(''), note = $state('');
	let invited = $state<{ name: string; display: string }[]>([]);
	/** Fill the page in with what a game was created with (Server/app/templates.py). What no longer exists is left as the page has it. */
	function fill(f: Json) {
		const s = f.settings || {};
		const has = (list: Json[] | undefined, id: unknown) => (list || []).some((x) => (x.id ?? x) === id);
		if (f.name) name = f.name;
		about = f.description || '';
		play = f.creator_plays !== false;
		if (f.random_stars) { map = RANDOM; rndStars = f.random_stars; }
		else map = has(O!.maps, s.map_id) ? s.map_id : 'original';
		const top = map === RANDOM ? O!.max_players || 12 : O!.maps.find((m: Json) => m.id === map)?.max_players || 4;
		n = Math.min(top, Math.max(2, f.seats?.length || 3));
		seats = Array.from({ length: 12 }, (_, i) => { const x = f.seats?.[i]; return x ? { kind: x.kind, invite: x.invite || '', ai_level: x.ai_level || 'balanced', entry: x.entry ? String(x.entry) : '', race: x.race || '' } : seat(i); });
		invited = f.invited || [];
		side = f.side_choice || 'pick'; vis = f.visibility || 'public'; autoStart = !!f.auto_start;
		artSet = has(O!.art_sets, f.art_set) || has(O!.themes, f.art_set) ? f.art_set : 'any';
		race = s.race_choice || 'pick'; shared = !!s.shared_races;
		dl = s.deadline_minutes ? `m${s.deadline_minutes}` : s.deadline_days ? String(s.deadline_days) : ''; missed = s.missed_turn || 'kick';
		noLimit = !s.turns; turns = s.turns || 44;
		wins = (s.win_conditions || []).filter((w: string) => w !== 'last_human' && has(O!.win_conditions, w));
		scenario = s.scenario || 'standard'; opening = scenario !== 'standard' || s.opening_purchase !== false; expanded = !!s.expanded_tech; sharing = s.shared_research !== false;
		ctf = !!s.capture_the_flag; disasters = s.disasters || 'off'; bio = !!s.bioweapons;
		kick = s.kicked_policy || 'ai'; takeover = s.takeover_level || 'balanced'; rejoin = s.rejoin_limit || 0;
		rules = (s.optional_rules || []).filter((r: string) => has(O!.optional_rules, r));
	}
	function useTemplate() {
		const t = templates.find((x) => x.name === using);
		if (!t) return;
		const kept = invited;
		fill(t.form);
		invited = kept;
		tName = t.name;
		note = editing ? '' : `The settings of the template '${t.name}' are filled in.`;
	}
	async function keepTemplate() {
		const same = templates.find((t) => t.name.toLowerCase() === tName.trim().toLowerCase());
		if (same && !confirm(`Replace your template '${same.name}'?`)) return;
		const r = await api('/api/me/templates', { name: tName, form: settings() });
		tMsg = r.ok ? `Saved. You find it at the top of this page.` : errorText(r);
		if (r.ok) templates = r.templates;
	}
	/** What a template holds: neither the game's name nor who is invited, nor your own side. */
	function settings() {
		const { me: _me, invited: _i, name: _n, ...form } = body(null);
		return form;
	}
	async function saveChanges() {
		busy = true;
		try {
			const r = await api('/api/me/templates', { name: tName, form: settings(), was: editing });
			if (r.ok) await goto(resolve('/templates'));
			else err = errorText(r);
		} catch (e) {
			err = (e as Error).message;
		}
		busy = false;
	}
	async function dropTemplate() {
		if (!confirm(`Delete your template '${using}'?`)) return;
		const r = await api('/api/me/templates/delete', { name: using });
		if (r.ok) (templates = r.templates), (using = '');
	}

	type Seat = { kind: 'open' | 'invite' | 'ai'; invite: string; ai_level: string; entry: string; race: string };
	const seat = (i: number): Seat => ({ kind: i >= 2 ? 'ai' : 'open', invite: '', ai_level: 'balanced', entry: '', race: '' });
	let name = $state(`${app.me?.name ?? 'My'}'s game`), map = $state('original'), n = $state(3), play = $state(true);
	let seats = $state<Seat[]>(Array.from({ length: 12 }, (_, i) => seat(i)));
	let rndStars = $state(54), shared = $state(false);
	const RANDOM = '__random';
	const M = $derived(map === RANDOM ? null : (O?.maps || []).find((m: Json) => m.id === map));
	const maxN = $derived(map === RANDOM ? O?.max_players || 12 : M?.max_players || 4);
	const entryNums = $derived(Array.from({ length: map === RANDOM ? n : M?.max_players || 4 }, (_, i) => i + 1));
	$effect(() => { if (n > maxN) n = maxN; });
	const T = $derived((O?.themes || []).find((t: Json) => t.id === artSet));
	const privateLook = $derived(!!T?.private);
	$effect(() => { if (M?.private || privateLook) vis = 'invite'; });
	let autoStart = $state(false), race = $state('pick'), side = $state('pick'), vis = $state('public'), dl = $state('3'), missed = $state('kick'); // dl: '' none, '3' days, 'm5' minutes (real time)
	let turns = $state(44), noLimit = $state(false), wins = $state<string[]>([]);
	let scenario = $state('standard'), opening = $state(true), expanded = $state(false), sharing = $state(true), ctf = $state(false), disasters = $state('off'), bio = $state(false);
	let kick = $state('ai'), takeover = $state('balanced'), rejoin = $state(0), rules = $state<string[]>([]);
	let artSet = $state('any'), about = $state('');
	let me = $state<Ident>({ race: null });

	const subRules = (parent: string) => (O?.optional_rules || []).filter((r: Json) => r.parent === parent);
	function toggleRule(id: string, on: boolean) {
		rules = on ? [...rules, id] : rules.filter((x) => x !== id && !subRules(id).some((s: Json) => s.id === x));
	}
	/** With two or more people the last human standing always wins: a way to win nobody has to pick. */
	const people = $derived(seats.slice(0, n).filter((s) => s.kind !== 'ai').length);
	const openSeats = $derived(seats.slice(0, n).filter((s) => s.kind === 'open').length - (play ? 1 : 0));
	/** As the server sees it (board/settings.py, `endless`): shielded colonies cannot be conquered without rule D. */
	const endless = $derived(!noLimit || wins.length ? '' : people < 2 && !ctf ? 'A solo game with no turn limit needs one of the ways to win below.'
		: rules.includes('D_weaker_shields') ? ''
		: `With no turn limit, ${[ctf && 'Capture the Flag', people > 1 && 'last human standing'].filter(Boolean).join(' and ')} cannot decide the game alone: colonies with a planet shield cannot be conquered. Pick optional rule D (weaker planet shields) or another way to win.`);
	const toggleWin = (id: string, on: boolean) => (wins = on ? [...wins, id] : wins.filter((x) => x !== id));

	async function create() {
		let randomMap: mapgen.StarMap | null = null;
		if (map === RANDOM)
			try {
				randomMap = mapgen.generate(+rndStars, Math.max(2, n), undefined, { odds: O?.star_odds }); // made here, checked by the server
			} catch (e) {
				err = `random map: ${(e as Error).message}`;
				return;
			}
		busy = true;
		const r = await api('/api/games', body(randomMap));
		busy = false;
		if (r.ok && app.aws) await app.load(); // the weekly count moved on
		if (r.ok) goto(resolve('/games/[id]', { id: r.id }));
		else err = errorText(r);
	}
	function body(randomMap: mapgen.StarMap | null) {
		return {
			name, description: about, creator_plays: play, side_choice: side, visibility: vis, art_set: artSet, auto_start: autoStart, invited: invited.map((p) => p.name), random_stars: map === RANDOM ? +rndStars : null,
			seats: seats.slice(0, n).map((s) => ({ kind: s.kind, invite: s.invite, ai_level: s.ai_level, entry: s.entry ? +s.entry : null, race: s.race || null })),
			me: play && race === 'pick' ? me : null,
			settings: { map_id: map === RANDOM ? 'original' : map, random_map: randomMap, shared_races: shared, deadline_days: dl && !dl.startsWith('m') ? +dl : null, deadline_minutes: dl.startsWith('m') ? +dl.slice(1) : null, missed_turn: missed, turns: noLimit ? null : turns, win_conditions: wins, scenario, opening_purchase: opening,
				expanded_tech: expanded, shared_research: sharing, disasters, bioweapons: bio, capture_the_flag: ctf, kicked_policy: kick, race_choice: race, takeover_level: takeover,
				rejoin_limit: rejoin, optional_rules: rules }
		};
	}
</script>

<main>
	<p>{#if editing}<a href={resolve('/templates')}>← Your templates</a>{:else}<a href={resolve('/')}>← Games</a>{/if}</p>
	<h2>{editing ? 'Edit a template' : 'Create a game'}</h2>
	{#if app.limited}<p class="muted" data-testid="free-limits">Free account: real-time games, more than {app.plan?.big_players} players, maps of {app.plan?.big_stars} stars or more
		and more than {app.plan?.free_ai_seats} AI players need a <a href={resolve('/subscribe')}>subscription</a>{app.soon}. Anyone can join your games.</p>{/if}
	{#if !app.can('creator')}
		<p class="muted">Ask an admin for the creator role to create games.</p>
	{:else if !O}
		<p class="muted">Loading…</p>
	{:else if gone}
		<p class="err" role="alert">{note}</p>
	{:else}
		{#if editing}<p class="muted">This changes the template only: no game is created, and games made from it before stay as they are.</p>
		{:else}<p class="row" data-testid="templates">{#if templates.length}<label class="inl">Start from a template <select bind:value={using} onchange={useTemplate}><option value="">none</option>{#each templates as t (t.name)}<option value={t.name}>{t.name}</option>{/each}</select></label>
			{#if using}<button onclick={dropTemplate}>Delete this template</button>{/if} <a class="button" href={resolve('/templates')}>Manage templates</a>
			{:else}<span class="muted">Templates: none yet. Make your settings, then save them under a name at the bottom of this page; next time you can start from them here.</span>{/if}</p>{/if}
		{#if note}<p class="muted" role="status" data-testid="filled">{note}</p>{/if}
		<div class="form">
			{#if editing}<label for="cName">Name of the template</label><input id="cName" maxlength="60" bind:value={tName} />
			{:else}<label for="cName">Name</label><input id="cName" maxlength="60" bind:value={name} />{/if}
			<label for="cAbout">Description</label>
			<div class="about"><p class="muted">Optional. What players should know before they join: how you want to play, your own rules, when you are online. You can change it until the game starts.</p>
				<DescriptionEditor id="cAbout" bind:value={about} /></div>
			<label for="cMap">Map</label>
			<span><select id="cMap" bind:value={map}>
					{#each O.maps as m (m.id)}<option value={m.id}>{m.name} ({m.stars} stars, up to {m.max_players} players){m.private ? ' · private' : ''}</option>{/each}
					<option value={RANDOM}>a new random map, just for this game</option>
				</select>
				{#if map === RANDOM}<label class="inl">stars <input aria-label="number of stars" type="number" min={O.random_map?.min || 10} max={O.random_map?.max || 500} bind:value={rndStars} style="width:5em" /></label>{/if}
				<a href={resolve('/maps')}>make or upload a map</a>
				{#if M?.private}<span class="muted">a private map: only for a game by invitation (players are AI or invited)</span>{/if}</span>
			<label for="cN">Players</label>
			<span><select id="cN" bind:value={n}>{#each Array.from({ length: maxN - 1 }, (_, i) => i + 2) as k (k)}<option value={k}>{k}</option>{/each}</select>
				<label class="inl"><input type="checkbox" bind:checked={play} /> I play in this game (first open seat)</label></span>
			{#each seats.slice(0, n) as s, i (i)}
				<span class="lab">Seat {i + 1}</span>
				<span class="seat" data-seat={i}>
					<select aria-label="Seat {i + 1} kind" bind:value={s.kind}><option value="open">open</option>{#if !editing}<option value="invite">invite a user</option>{/if}<option value="ai">AI</option></select>
					{#if s.kind === 'invite'}<input aria-label="Seat {i + 1} user name" placeholder="user name" bind:value={s.invite} /><PlayerSearch one label="Find a player for seat {i + 1}" onpick={([p]) => (s.invite = p.name)} />{/if}
					{#if s.kind === 'ai'}
						<select aria-label="Seat {i + 1} AI level" bind:value={s.ai_level}>{#each O.ai_levels as l (l)}<option>{l}</option>{/each}</select>
						<select aria-label="Seat {i + 1} AI race" bind:value={s.race}><option value="">race: any free one</option>{#each O.sides as sd (sd.id)}<option value={sd.id}>{sd.name}</option>{/each}</select>
					{/if}
					<select aria-label="Seat {i + 1} entry point" bind:value={s.entry}><option value="">entry point: any</option>{#each entryNums as e (e)}<option value={String(e)}>entry point {e}</option>{/each}</select>
				</span>
			{/each}
			{#if !editing}<span class="lab top">Invite players</span>
			<div class="wide"><PlayerPicker bind:value={invited} />
				<span class="muted">Each gets an announcement. You can invite more players than there are open seats: the first to take them get in.{#if invited.length && !openSeats}{' '}<b class="err">There is no open seat for them.</b>{/if}</span></div>{/if}
			<label for="cRace">Races</label>
			<select id="cRace" bind:value={race}><option value="pick">each player picks a race or Human</option><option value="by_seat">set by entry point</option><option value="random">assigned at random</option></select>
			<span class="lab">Shared races</span>
			<label class="inl"><input type="checkbox" bind:checked={shared} /> players may share a race (each copy plays by the race's rules, with its own title and color); without it, seats past the four races play as Humans</label>
			{#if play && race === 'pick' && !editing}<span class="lab">Your side</span><IdentPicker sides={O.sides} bind:value={me} />{/if}
			<label for="cSide">Entry points</label>
			<select id="cSide" bind:value={side}><option value="pick">each player picks</option><option value="random">assigned at random at the start</option></select>
			<label for="cVis">Who can join</label>
			<select id="cVis" bind:value={vis}><option value="public" disabled={!!M?.private || privateLook}>anyone (open seats)</option><option value="invite">invited users only, or with the invitation link</option></select>
			<label for="cAuto">Start the game</label>
			<select id="cAuto" bind:value={autoStart}><option value={false}>when I press Start</option><option value={true}>by itself when every seat is taken</option></select>
			<label for="cDl">Turn time limit</label>
			<select id="cDl" bind:value={dl}><option value="">none (test game)</option>
				<optgroup label="days">{#each [1, 2, 3, 5, 7, 10, 14, 21, 30] as d (d)}<option value={String(d)}>{d} day{d > 1 ? 's' : ''}</option>{/each}</optgroup>
				{#if !app.limited}<optgroup label="real time (everyone plays at once)">{#each [1, 2, 3, 5, 10, 15] as d (d)}<option value={`m${d}`}>{d} minute{d > 1 ? 's' : ''}</option>{/each}</optgroup>{/if}</select>
			<label for="cMissed">A player who misses the time limit</label>
			<select id="cMissed" bind:value={missed} disabled={!dl}><option value="kick">leaves the game (see "A player who leaves")</option><option value="skip">is skipped: their turn is played as if they ended it without orders</option></select>
			<label for="cTurns">Game length</label>
			<span><input id="cTurns" type="number" min="44" max="999" bind:value={turns} disabled={noLimit} style="width:5em" /> turns
				<label class="inl"><input type="checkbox" bind:checked={noLimit} /> no turn limit</label></span>
			<span class="lab">Ways to win</span>
			<span>
				{#if endless}<span class="err" style="display: block" role="alert" data-testid="endless">{endless}</span>{/if}
				<label class="blk"><input type="checkbox" checked={people > 1} disabled /> Last human standing: everybody else who is a person is out or has left {people > 1 ? '(always on with two or more people)' : '(not in a solo game)'}</label>
				{#each O.win_conditions.filter((w: Json) => w.id !== 'last_human') as w (w.id)}<label class="blk"><input type="checkbox" checked={wins.includes(w.id)} onchange={(e) => toggleWin(w.id, e.currentTarget.checked)} /> {w.id === 'terran10' ? terranText(terranGoal(O, map === RANDOM ? null : map, +rndStars), map === RANDOM) : w.name} (first to reach it wins)</label>{/each}
				<span class="muted">The others are optional (the game can end early); a game with no turn limit needs at least one, or rule D (weaker planet shields) with two or more people or Capture the Flag. Points decide otherwise: 3 per terran planet you control, 1 per sub-terran.
					The ones you pick may be better suited to longer games. How many terran planets it takes depends on the map: on the number of its stars and their colors{map === RANDOM ? '. The exact number is known when the game is created' : ''}.</span>
			</span>
			<label for="cScen">Scenario</label>
			<span><select id="cScen" bind:value={scenario}><option value="standard">standard (enter from the edge)</option><option value="space_gamer_2">quick start (home colonies)</option></select>
				{#if scenario === 'standard'}<label class="inl"><input type="checkbox" bind:checked={opening} /> opening purchase (25 EDP)</label>
				{:else}<span class="muted" data-testid="quickstart">no opening purchase: you begin with a colonized home star, more ships, Industrial Technology and Speed 3 instead</span>{/if}</span>
			<span class="lab">Technology</span>
			<span><label class="inl"><input type="checkbox" bind:checked={expanded} /> expanded technology variant (carriers for patrol boats, mega missile bases, climate control, Improved Defense; corvettes need research).</label> <span class="muted"><b>Better in long games:</b> it has more to pay for, and most of level 3 and 4 comes after turn 44.</span></span>
			<span class="lab">Capture the Flag</span>
			<span><label class="inl"><input type="checkbox" bind:checked={ctf} /> each player gets a capital (a new star by their entry point, 20 million colony); lose it and your empire falls; the last capital standing wins.</label> <span class="muted">May be better suited to longer games.</span></span>
			<label for="cDis">Random disasters</label>
			<span><select id="cDis" bind:value={disasters}>{#each O.disasters || ['off'] as d (d)}<option>{d}</option>{/each}</select>
				<span class="muted">meteors, asteroids, solar flares and plague (normal: about 1 in 60 per colony each turn); adds Medicine research. Fine at any length; the higher Medicine levels need a long game.</span></span>
			<span class="lab">Bioweapons</span>
			<span><label class="inl"><input type="checkbox" bind:checked={bio} /> research that makes plagues against one species, released by ships; adds Medicine research (cheaper than with disasters alone), and standing orders to turn scouts away and for quarantine. Scouts that may land trade star charts with the colony.</label> <span class="muted"><b>Better in long games:</b> 36 turns or more; the first plagues come out around turn 30. With random disasters nobody can be sure that a plague was made.</span></span>
			<label for="cKick">A player who leaves</label>
			<span><select id="cKick" bind:value={kick}><option value="ai">an AI takes over</option><option value="freeze">empire frozen</option><option value="remove">empire removed</option></select>
				{#if kick === 'ai'}<select aria-label="AI level that takes over" bind:value={takeover}>{#each O.ai_levels as l (l)}<option>{l}</option>{/each}</select>{/if}</span>
			<label for="cRejoin">Times a player may be let back in</label>
			<span><select id="cRejoin" bind:value={rejoin}>{#each [0, 1, 2, 3, 4, 5] as k (k)}<option value={k}>{k}</option>{/each}</select>
				<span class="muted">(missed the time limit or resigned; not after "empire removed")</span></span>
			<fieldset class="group">
				<legend>Optional rules</legend>
				<p class="muted hint">C, D and E are about late technologies: they need 44 turns or more. So do the higher levels of I, and J, K, L, P, Q, R, S and T are at their best in games of 60 turns or more. <a href={resolve('/help') + '#help-length'} target="_blank" rel="noopener">Which rules suit a long game?</a></p>
				<div class="rules">
				<label class="blk" title="What any colony pays for a technology counts for your whole empire. Without this rule each colony pays for its own, and the first to pay in full gives it to all."><input type="checkbox" bind:checked={sharing} /> Colonies share research</label>
				{#each O.optional_rules.filter((r: Json) => r.id !== 'H_victory' && (!r.parent || r.parent === 'H_victory')) as r (r.id)}
					<label class="blk" title={r.summary}><input type="checkbox" checked={rules.includes(r.id)} onchange={(e) => toggleRule(r.id, e.currentTarget.checked)} /> {r.name || r.id}</label>
					{#each subRules(r.id) as sr (sr.id)}
						<label class="blk sub" title={sr.summary}><input type="checkbox" checked={rules.includes(sr.id)} disabled={!rules.includes(r.id)} onchange={(e) => toggleRule(sr.id, e.currentTarget.checked)} /> ↳ {sr.name || sr.id}</label>
					{/each}
					{#if r.id === 'G_racial_advantages'}
						<div class="muted sub">{#each Object.entries(O.advantages) as [k, t] (k)}<div><b>{(O.sides.find((s: Json) => s.id === k) || {}).name || k}:</b> {t}</div>{/each}<div>Humans have no advantage.</div></div>
					{/if}
				{/each}
				</div>
			</fieldset>
			<label for="cArt">Look (art set)</label>
			<span><select id="cArt" bind:value={artSet}><option value="any">Account look (each player's own)</option>{#each ART_SETS.filter((a) => (O.art_sets || ['minimal']).includes(a.id)) as a (a.id)}<option value={a.id}>{a.name}</option>{/each}
				{#if O.themes?.length}<optgroup label="creators' themes">{#each O.themes as t (t.id)}<option value={t.id}>{t.name}{t.private ? ' (yours, private)' : ` (by ${t.author})`}</option>{/each}</optgroup>{/if}</select>
				<a href={resolve('/art') + (artSet === 'any' ? '' : '?set=' + artSet)} target="_blank">see samples</a>
				<a href={resolve('/themes')}>make a theme</a>
				<span class="muted">pick one to give this game a look of its own: every player then sees it while playing{privateLook ? '; a private theme: only for a game by invitation' : ''}</span></span>
		</div>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		{#if editing}<p class="row"><button class="primary" disabled={busy || !tName.trim()} onclick={saveChanges}>Save changes</button> <a class="button" href={resolve('/templates')}>Cancel</a></p>
		{:else}<p><button class="primary" disabled={busy} onclick={create}>Create</button></p>
		<p class="row" data-testid="keep"><label class="inl">Keep these settings as a template <input maxlength="60" placeholder="its name" bind:value={tName} /></label>
			<button disabled={!tName.trim()} onclick={keepTemplate}>Save the template</button> <span class="muted" role="status">{tMsg || 'Seats, rules and description; not who is invited.'}</span></p>{/if}
	{/if}
</main>

<style>
	.form { display: grid; grid-template-columns: minmax(120px, 210px) 1fr; gap: 8px 12px; align-items: center; }
	@media (min-width: 1200px) { .form { grid-template-columns: repeat(2, minmax(120px, 210px) 1fr); column-gap: 20px; } }       /* two settings side by side */
	.form > label, .lab { color: var(--muted); }
	.form > * { min-width: 0; }
	.form > .about, .form > .wide { grid-column: 2 / -1; }
	.form > .about p { margin: 0 0 6px; }
	.form > label[for='cAbout'], .form > .top { grid-column: 1; align-self: start; }
	.seat { display: flex; gap: 6px; flex-wrap: wrap; }
	.inl { display: inline-flex; gap: 6px; align-items: center; color: var(--text); }
	.blk { display: block; color: var(--text); }
	.sub { margin-left: 22px; }
	.group { grid-column: 1 / -1; margin: 4px 0; padding: 6px 12px 10px; border: 1px solid var(--border); border-radius: 8px; }
	.rules { columns: 28rem; column-gap: 28px; }
	.rules > * { break-inside: avoid; }
	.rules > .sub { break-before: avoid; }
	.group legend { padding: 0 6px; color: var(--muted); }
	select, input:not([type='checkbox']) { max-width: 100%; min-width: 0; }
	@media (max-width: 600px) { .form { grid-template-columns: minmax(0, 1fr); } .form > .about, .form > .wide { grid-column: 1; } .inl { display: flex; } }
</style>
