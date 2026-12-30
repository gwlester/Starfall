<script lang="ts">
	// Admin: users and their roles, running games and those not started, star maps waiting for review, announcements, feedback.
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import { api, errorText, type Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import MessageDialog from '#lib/components/MessageDialog.svelte';
	import DateTimeField from '#lib/components/DateTimeField.svelte';
	import { when } from '#lib/lobby.ts';
	import { pref } from '#lib/session.ts';
	import { planQuickGames, QUICK_MAX, SOLO_AIS } from '#lib/quick.ts';

	const ROLES = ['join', 'view', 'creator', 'admin'];
	const ROLE_HELP: Record<string, string> = { join: 'join games that have not started', view: 'see games in play and finished games', creator: 'create games', admin: 'this screen' };
	// sections fold; all start closed, and the ones opened are remembered on this device
	let opened = $state<string[]>((pref('adminOpen') || '').split(',').filter(Boolean));
	function fold(id: string, open: boolean) {
		if (open === opened.includes(id)) return;
		opened = open ? [...opened, id] : opened.filter((x) => x !== id);
		pref('adminOpen', opened.join(',') || null);
	}
	let MP = $state<Json>({ pending: [], public: [] });
	let TH = $state<Json>({ pending: [], public: [] });
	let U = $state<Json | null>(null), G = $state<Json[]>([]), W = $state<Json[]>([]), A = $state<Json[]>([]), F = $state<Json[]>([]);
	let msg = $state(''), bad = $state(false);
	let annText = $state(''), annStart = $state(''), annEnd = $state(''), annMsg = $state('');
	const say = (t: string, b = false) => ((msg = t), (bad = b));
	let quickLimit = $state('d3'), quickN = $state(3), quickKind = $state<'open' | 'solo'>('open'), soloAis = $state(3), soloLevel = $state('balanced'), quickBusy = $state(false), quickMsg = $state(''), quickMade = $state<Json[]>([]);

	async function quickGames() {
		quickBusy = true;
		quickMsg = '';
		try {
			const o = await api('/api/options');
			const plan = planQuickGames(quickN, o.maps || [], o.star_odds, Math.random, quickKind === 'solo' ? { ais: soloAis, level: soloLevel } : undefined);
			const r = await api('/api/admin/quick', { time_limit: quickLimit, games: plan.map(({ label: _l, ...g }) => g) });
			quickMade = (r.made || []).map((id: string, k: number) => { const g = plan[r.at[k]]; return { id, label: g.ais ? `solo against ${g.ais} AI${g.ais > 1 ? 's' : ''} (${g.ai_level}), ${g.label}` : `${g.players} players, ${g.label}` }; });
			quickMsg = r.ok ? `Made ${r.made.length} quick game${r.made.length === 1 ? '' : 's'}.` : errorText(r);
		} catch (e) {
			quickMsg = (e as Error).message;
		}
		quickBusy = false;
	}
	const never = (t?: number | null) => when(t) || 'never';

	// Games kept open (Admin -> Quick games): how many of each kind the server keeps for visitors.
	let keep = $state<Json[]>([]), keepMsg = $state('');
	const edited = () => (keepMsg = 'Not saved yet.');
	async function quickSettings(save = false) {
		const r = await api('/api/admin/quick_settings', save ? { keep: keep.map((k) => ({ ...k, games: +k.games })) } : undefined);
		if (r.ok) keep = r.keep || [];
		keepMsg = save ? (r.ok ? 'Saved.' + (r.made ? ` Made ${r.made} game${r.made === 1 ? '' : 's'}.` : '') : errorText(r)) : '';
	}

	// Subscriptions by hand, beside the bought ones (ToDo 7): a date (YYYY-MM-DD, through the end of that day UTC) or none.
	const day = (t?: number | null) => (t ? new Date(t * 1000).toISOString().slice(0, 10) : '');
	const until = (d: string) => (d ? Date.parse(d + 'T23:59:59Z') / 1000 : 0);

	async function users() {
		U = await api('/api/admin/users');
	}
	async function games() {
		const r = await api('/api/admin/games');
		G = r.games || [];
		W = r.waiting || [];
	}
	/** How the computer players do, by level and race: in people's games and in test games. */
	let R = $state<Json | null>(null), rSort = $state('level');
	async function aiRecord() {
		R = await api('/api/admin/ai_record');
	}
	const share = (r?: Json) => (r ? `${Math.round((100 * r.won) / r.games)}%` : '–');
	const mean = (r: Json | undefined, k: string) => (r ? (r[k] / r.games).toFixed(1) : '–');
	const raceName = (id: string) => R?.races.find((x: Json) => x.id === id)?.name || id;
	const aiRows = $derived(rSort === 'race' ? (R?.races || []).flatMap((x: Json) => R!.rows.filter((r: Json) => r.race === x.id)) : R?.rows || []);
	async function announcements() {
		A = (await api('/api/admin/announcements')).announcements || [];
	}
	async function maps() {
		MP = await api('/api/admin/maps');
	}
	async function review(m: Json, approve: boolean) {
		const note = approve ? '' : prompt(`Why is '${m.name}' not approved? (sent to ${m.author_display || m.owner})`, '') ?? null;
		if (note === null) return;
		const r = await api(`/api/admin/maps/${m.id}/review`, { approve, note });
		say(r.ok ? `'${m.name}' is ${r.status === 'public' ? 'public' : 'not approved'}.` : errorText(r), !r.ok);
		await maps();
	}
	async function themes() {
		TH = await api('/api/admin/themes');
	}
	async function reviewTheme(t: Json, approve: boolean) {
		const note = approve ? '' : prompt(`Why is '${t.name}' not approved? (sent to ${t.author_display || t.owner})`, '') ?? null;
		if (note === null) return;
		const r = await api(`/api/admin/themes/${t.id}/review`, { approve, note });
		say(r.ok ? `'${t.name}' is ${r.status === 'public' ? 'public' : 'not approved'}.` : errorText(r), !r.ok);
		await themes();
	}
	async function feedback() {
		F = (await api('/api/admin/feedback')).feedback || [];
	}
	onMount(() => {
		if (app.can('admin')) Promise.all([users(), games(), maps(), themes(), announcements(), feedback(), messages(), quickSettings()]);
	});

	async function setUser(name: string, body: Json) {
		const r = await api(`/api/admin/users/${encodeURIComponent(name)}`, body);
		if (r.ok) say(`Saved ${name}.`);
		else say(errorText(r), true);
		await users();
	}
	async function reset(name: string) {
		if (!confirm(app.aws ? `Reset ${name}'s password? Cognito emails them a code to choose a new one; the old one stops working.`
			: `Give ${name} a new password? Their current password (or system password) stops working and they are signed out.`)) return;
		const r = await api(`/api/admin/users/${encodeURIComponent(name)}/reset`, {});
		if (r.ok && r.emailed) say(`Cognito has emailed ${name} a code to choose a new password.`);
		else if (r.ok) say(`New password for ${name}: ${r.password}  (shown once; give it to them, they can change it on their account page)`);
		else say(errorText(r), true);
		await users();
	}
	async function endGame(g: Json) {
		if (!confirm(`End '${g.name}' now? It is scored as it stands and cannot be resumed.`)) return;
		const r = await api(`/api/admin/games/${g.id}/end`, {});
		say(r.ok ? `Ended '${g.name}'.` : errorText(r), !r.ok);
		await games();
	}
	async function deleteGame(g: Json) {
		if (!confirm(`Delete '${g.name}' for everyone?`)) return;
		const r = await api(`/api/games/${g.id}/delete`, {});
		say(r.ok ? `Deleted '${g.name}'.` : errorText(r), !r.ok);
		await games();
	}
	const epoch = (v: string) => (v ? new Date(v).getTime() / 1000 : null);
	async function addAnn() {
		const r = await api('/api/admin/announcements', { text: annText, start: epoch(annStart), end: epoch(annEnd) });
		annMsg = r.ok ? 'Added.' : errorText(r);
		if (r.ok) {
			annText = '';
			await announcements();
		}
	}
	async function delAnn(id: number) {
		await api(`/api/admin/announcements/${id}/delete`, {});
		await announcements();
	}
	// Messages to one user, and answers to feedback
	let S = $state<Json[]>([]), writing = $state<{ to: string; feedback?: Json } | null>(null);
	const canGet = (name: string) => !!U?.users?.some((u: Json) => u.name === name && !u.disabled);      // guests and deleted accounts cannot
	let show = $state<'all' | 'unread' | 'read'>('all'), type = $state<'all' | 'reply' | 'message' | 'warning'>('all'), sentFrom = $state(''), sentTo = $state('');      // dates: YYYY-MM-DD, whole days here
	const between = (t: number, from: string, to: string) => (!from || t * 1000 >= +new Date(from + 'T00:00:00')) && (!to || t * 1000 <= +new Date(to + 'T23:59:59.999'));
	const shown = $derived(S.filter((m) => (show === 'all' || (show === 'read') === !!m.read) && (type === 'all' || m.kind === type) && between(m.time, sentFrom, sentTo)));
	let fbDoneIs = $state<'no' | 'yes' | 'all'>('no'), fbReplied = $state<'no' | 'yes' | 'all'>('all'), fbFrom = $state(''), fbTo = $state('');
	const is = (want: string, x: unknown) => want === 'all' || (want === 'yes') === !!x;
	const fbFiltered = $derived(fbDoneIs !== 'no' || fbReplied !== 'all' || !!fbFrom || !!fbTo);
	const fbShown = $derived(F.filter((f) => is(fbDoneIs, f.done) && is(fbReplied, f.replied) && between(f.time, fbFrom, fbTo)));
	async function messages() {
		S = (await api('/api/admin/messages')).messages || [];
	}
	async function sent() {
		say(`Sent to ${writing?.to}.`);
		writing = null;
		await Promise.all([messages(), feedback()]);
	}
	async function fbDone(id: number, done: boolean) {
		await api(`/api/admin/feedback/${id}`, { done });
		await feedback();
	}
</script>

<main>
	<h1>Admin</h1>
	{#if !app.can('admin')}
		<p class="err">This page is for admins.</p>
	{:else}
		{#if msg}<p class={bad ? 'err' : 'ok'} role="status">{msg}</p>{/if}
		<details class="sec" data-section="users" open={opened.includes('users')} ontoggle={(e) => fold('users', e.currentTarget.open)}>
		<summary>{@render head('Users', U?.users ? `${U.users.length}` : '')}</summary>
		{#if U?.error}<p class="err">{U.error}</p>{:else if U}
			{#if app.aws}<p class="muted">People sign in through Cognito. "Subscribed until": a date gives that account a subscription through the end of that day (UTC); clear it to end it.</p>
			{:else}<p class="muted">"System password" users sign in with this computer's account password through PAM, from anywhere. The server runs as '{U.server_account}': {U.pam_note}</p>{/if}
			<div class="wrap"><table>
				<thead><tr><th>User</th><th>Email</th>{#each ROLES as x (x)}<th title={ROLE_HELP[x]}>{x}</th>{/each}{#if app.aws}<th>Subscribed until</th><th title="when they last agreed to the terms of service, and from which IP address">Agreed to terms</th>{:else}<th title="sign in with this computer's account password (PAM)">system password</th>{/if}<th>Disabled</th><th>Created</th><th>Last sign-in</th><th></th></tr></thead>
				<tbody>
					{#each U.users as u (u.name)}
						<tr class={{ off: u.disabled }} data-user={u.name}>
							<td><b>{u.name}</b>{u.name === app.me?.name ? ' (you)' : ''}{u.display && u.display !== u.name ? ` · ${u.display}` : ''}</td><td>{u.email}</td>
							{#each ROLES as x (x)}
								<td><input type="checkbox" aria-label="{u.name}: {x}" checked={u.roles.includes(x)}
									onchange={(e) => setUser(u.name, { roles: e.currentTarget.checked ? [...u.roles, x] : u.roles.filter((r: string) => r !== x) })} /></td>
							{/each}
							{#if app.aws}<td><DateTimeField quiet dateOnly label="{u.name}: subscribed until" value={day(u.subscribed_until)} onchange={(d) => setUser(u.name, { subscribed_until: until(d) })} />{#if u.bought_until}<br /><span class="muted">paid until {when(u.bought_until)}</span>{/if}</td>
								<td title={u.terms ? 'version ' + u.terms.version : undefined}>{#if u.terms}{when(u.terms.at)}<br /><span class="muted">{u.terms.ip || 'address not recorded'}</span>{:else}not yet{/if}</td>
							{:else}<td><input type="checkbox" aria-label="{u.name}: system password" checked={u.system_auth} onchange={(e) => setUser(u.name, { system_auth: e.currentTarget.checked })} /></td>{/if}
							<td><input type="checkbox" aria-label="{u.name}: disabled" checked={u.disabled} onchange={(e) => setUser(u.name, { disabled: e.currentTarget.checked })} /></td>
							<td>{never(u.created)}</td><td>{never(u.last_seen)}</td>
							<td>{#if !u.disabled}<button aria-label="Message {u.name}" onclick={() => (writing = { to: u.name })}>Message…</button> {/if}{#if app.aws && u.via && u.via !== 'cognito'}<span class="muted">signs in with {u.via}</span>{:else}<button onclick={() => reset(u.name)}>Reset password</button>{/if}</td>
						</tr>
					{/each}
				</tbody>
			</table></div>
		{/if}
		</details>
		<details class="sec" data-section="quick" open={opened.includes('quick')} ontoggle={(e) => fold('quick', e.currentTarget.open)}>
		<summary>{@render head('Quick games', '')}</summary>
		<p class="muted">Public games for visitors to join, made by "Sun Barons": 2 to 8 open seats each, on a random map (built-in, approved, or made here), the turn time limit you pick (3 days unless you change it; minutes make real-time games), a missed turn is skipped. A quick game starts when its last seat is taken (only then); in a real-time game, players who are not on the site at that moment lose their seats and it waits for others. It stays open until it fills or you delete it.
			A <i>solo</i> game has one open seat and the AIs you choose, so it starts as soon as someone joins.</p>
		<div class="row">
			<label>Kind <select aria-label="quick game kind" bind:value={quickKind}>
				<option value="open">open to all (2 to 8 players)</option><option value="solo">solo against AIs</option>
			</select></label>
			{#if quickKind === 'solo'}
				<label>AIs <select aria-label="AIs in each solo game" bind:value={soloAis}>{#each Array.from({ length: SOLO_AIS[1] - SOLO_AIS[0] + 1 }, (_, i) => i + SOLO_AIS[0]) as n (n)}<option value={n}>{n}</option>{/each}</select></label>
				<label>AI level <select aria-label="AI level in solo games" bind:value={soloLevel}>{#each ['cowardly', 'cautious', 'balanced', 'aggressive', 'random'] as l (l)}<option value={l}>{l}</option>{/each}</select></label>
			{/if}
			<label>How many <select aria-label="how many quick games" bind:value={quickN}>{#each Array.from({ length: QUICK_MAX }, (_, i) => i + 1) as n (n)}<option value={n}>{n}</option>{/each}</select></label>
			<label>Turn time limit <select aria-label="quick game time limit" bind:value={quickLimit}>
				{@render limits()}
			</select></label>
			<button class="primary" onclick={quickGames} disabled={quickBusy}>Make quick games</button>
		</div>
		{#if quickMsg}<p class="muted" role="status" data-testid="quick-msg">{quickMsg}</p>{/if}
		{#if quickMade.length}<ul>{#each quickMade as q (q.id)}<li><a href={resolve('/games/[id]', { id: q.id })}>Quick game</a>: {q.label}</li>{/each}</ul>{/if}
		<h3>Games kept open</h3>
		<p class="muted">The server keeps at least this many public games of each kind open to join. It makes the missing ones when you save, when a game starts or is deleted, and every morning, on the smallest built-in maps that seat the players. Players' own public games count too, if every seat is for a person. To get rid of a kind, delete its row and save first, then delete its games.</p>
		{#if keep.length}
			<div class="wrap"><table data-testid="keep">
				<thead><tr><th>Players</th><th>Turn time</th><th>Keep open</th><th></th></tr></thead>
				<tbody>
					{#each keep as k, i (k)}
						<tr><td><select aria-label="players, row {i + 1}" bind:value={k.players} onchange={edited}>{#each [2, 3, 4, 5, 6, 7, 8] as n (n)}<option value={n}>{n}</option>{/each}</select></td>
							<td><select aria-label="turn time, row {i + 1}" bind:value={k.time_limit} onchange={edited}>{@render limits()}</select></td>
							<td><input type="number" min="0" max="10" aria-label="games to keep open, row {i + 1}" bind:value={k.games} oninput={edited} style="width:4.5em" /></td>
							<td><button onclick={() => { keep = keep.filter((x) => x !== k); edited(); }} aria-label="Delete row {i + 1}">Delete</button></td></tr>
					{/each}
				</tbody>
			</table></div>
		{:else}<p class="muted">None: no games are made by themselves.</p>{/if}
		<div class="row">
			<button onclick={() => { keep = [...keep, { players: 2, time_limit: 'd3', games: 3 }]; edited(); }} disabled={keep.length >= 12}>Add a row</button>
			<button class="primary" onclick={() => quickSettings(true)}>Save</button>
			{#if keepMsg}<span class="muted" role="status" data-testid="keep-msg">{keepMsg}</span>{/if}
		</div>
		</details>
		<details class="sec" data-section="games" open={opened.includes('games')} ontoggle={(e) => fold('games', e.currentTarget.open)}>
		<summary>{@render head('Running games', `${G.length}`)}</summary>
		<p class="muted">End a game that runs too long: it is scored as it stands and every player is told.</p>
		{#if G.length}
			<div class="wrap"><table>
				<thead><tr><th>Game</th><th>Creator</th><th>Turn</th><th>Players</th><th>Started</th><th>Last turn played</th><th></th></tr></thead>
				<tbody>
					{#each G as g (g.id)}
						<tr><td><b>{g.name}</b></td><td>{g.creator}</td><td>{g.turn}{g.turns ? ' of ' + g.turns : ' (no limit)'}</td><td>{g.players.join(', ')}</td>
							<td>{never(g.started)}</td><td>{never(g.last_turn_at)}</td><td><button onclick={() => endGame(g)}>End now</button></td></tr>
					{/each}
				</tbody>
			</table></div>
		{:else}<p class="muted">No running games.</p>{/if}
		</details>
		<details class="sec" data-section="waiting" open={opened.includes('waiting')} ontoggle={(e) => fold('waiting', e.currentTarget.open)}>
		<summary>{@render head('Not started', `${W.length}`)}</summary>
		<p class="muted">Games that wait for players or for their creator. Quick games come last; one that you delete is made anew if it is on the list of games to keep open.</p>
		{#if W.length}
			<div class="wrap"><table>
				<thead><tr><th>Game</th><th>Creator</th><th>Joined</th><th>Free seats</th><th>Created</th><th>Deleted if not started by</th><th></th></tr></thead>
				<tbody>
					{#each W as g (g.id)}
						<tr><td><a href={resolve('/games/[id]', { id: g.id })}><b>{g.name}</b></a>{g.public ? '' : ' (by invitation)'}</td><td>{g.creator}</td>
							<td>{[...g.players, ...(g.ais ? [`${g.ais} AI${g.ais > 1 ? 's' : ''}`] : [])].join(', ') || 'nobody'}</td><td>{g.free}</td>
							<td>{never(g.created)}</td><td>{never(g.delete_at)}</td><td><button onclick={() => deleteGame(g)}>Delete</button></td></tr>
					{/each}
				</tbody>
			</table></div>
		{:else}<p class="muted">Every game has started.</p>{/if}
		</details>
		<details class="sec" data-section="ais" open={opened.includes('ais')} ontoggle={(e) => { fold('ais', e.currentTarget.open); if (e.currentTarget.open) aiRecord(); }}>
			<summary>{@render head('How the computer players do', '')}</summary>
			{#if R?.rows}
				<p class="muted">People's games: {R.games} finished with computer players that were there from the start.{#if R.tests.games}{' '}Test games: {R.tests.games}, of {R.tests.empires} computer players each, {R.tests.turns} turns, any level and race against any other;
					every second one with the races' advantages. With {R.tests.empires} empires, an even share of wins is {Math.round(100 / (R.tests.empires || 4))}%.{:else}{' '}No test games on this server.{/if}</p>
				<label>By <select bind:value={rSort}><option value="level">level</option><option value="race">race</option></select></label>
				<div class="wide"><table class="ais"><thead><tr><th rowspan="2">Level</th><th rowspan="2">Race</th><th colspan="4">Test games</th><th colspan="5">People's games</th></tr>
					<tr><th>played</th><th>won</th><th>points</th><th>place</th><th>played</th><th>won</th><th>points</th><th>place</th><th>of</th></tr></thead><tbody>
					{#each aiRows as r (r.level + r.race)}<tr><td>{r.level}</td><td>{raceName(r.race)}</td>
						<td>{r.tests?.games ?? 0}</td><td>{share(r.tests)}</td><td>{mean(r.tests, 'points')}</td><td>{mean(r.tests, 'place')}</td>
						<td>{r.played?.games ?? 0}</td><td>{share(r.played)}</td><td>{mean(r.played, 'points')}</td><td>{mean(r.played, 'place')}</td><td>{mean(r.played, 'of')}</td></tr>{/each}
				</tbody></table></div>
				<p class="muted">Points and place are averages. Lessons and games an admin ended do not count, nor a computer player that took over from a person.</p>
			{:else}<p class="muted">Loading…</p>{/if}
		</details>
		<details class="sec" data-section="maps" open={opened.includes('maps')} ontoggle={(e) => fold('maps', e.currentTarget.open)}>
		<summary>{@render head('Star maps', `${MP.pending?.length || 0} waiting`)}</summary>
		<p class="muted">Creators offer their maps to everyone; approve them to make them public. Open one to look before you decide. Taking a public map back (not approved) leaves games already using it alone.</p>
		{#each MP.pending || [] as m (m.id)}
			<div class="note" data-review={m.id}>
				<b>{m.name}</b> by {m.author_display || m.owner} · {m.stars} stars · up to {m.max_players} players · <a href={resolve('/maps') + '?view=' + m.id}>open</a>
				<span class="right"><button onclick={() => review(m, true)}>Approve</button> <button onclick={() => review(m, false)}>Not approved</button></span>
				{#if m.description}<div class="text">{m.description}</div>{/if}
			</div>
		{:else}<p class="muted">No maps waiting.</p>{/each}
		{#if MP.public?.length}
			<details><summary>Public maps from creators ({MP.public.length})</summary>
				{#each MP.public as m (m.id)}
					<div class="note">{m.name} by {m.author_display || m.owner} · <a href={resolve('/maps') + '?view=' + m.id}>open</a> <button class="right" onclick={() => review(m, false)}>Take back</button></div>
				{/each}
			</details>
		{/if}
		</details>
		<details class="sec" data-section="themes" open={opened.includes('themes')} ontoggle={(e) => fold('themes', e.currentTarget.open)}>
		<summary>{@render head('Themes', `${TH.pending?.length || 0} waiting`)}</summary>
		<p class="muted">Creators offer their themes (their own look: colors, a font, SVG pictures cleaned by the server) to everyone; approve them to offer them in every game. Open the samples to look before you decide.</p>
		{#each TH.pending || [] as t (t.id)}
			<div class="note" data-review-theme={t.id}>
				<b>{t.name}</b> by {t.author_display || t.owner} · {t.pictures} pictures · <a href={resolve('/art') + '?set=theme:' + t.id} target="_blank">samples</a>
				<span class="right"><button onclick={() => reviewTheme(t, true)}>Approve</button> <button onclick={() => reviewTheme(t, false)}>Not approved</button></span>
				{#if t.description}<div class="text">{t.description}</div>{/if}
			</div>
		{:else}<p class="muted">No themes waiting.</p>{/each}
		{#if TH.public?.length}
			<details><summary>Public themes ({TH.public.length})</summary>
				{#each TH.public as t (t.id)}
					<div class="note">{t.name} by {t.author_display || t.owner} · <a href={resolve('/art') + '?set=theme:' + t.id} target="_blank">samples</a> <button class="right" onclick={() => reviewTheme(t, false)}>Take back</button></div>
				{/each}
			</details>
		{/if}
		</details>
		<details class="sec" data-section="announcements" open={opened.includes('announcements')} ontoggle={(e) => fold('announcements', e.currentTarget.open)}>
		<summary>{@render head('Announcements', `${A.length}`)}</summary>
		<p class="muted">Shown to every signed-in user as a banner on every page, between the start and end (leave either empty for "now" / "until deleted"), until they dismiss it.</p>
		<textarea rows="2" maxlength="1000" aria-label="Announcement text" placeholder="e.g. Down for maintenance 22:00–23:00" bind:value={annText}></textarea>
		<div class="row">
			<DateTimeField label="Start" bind:value={annStart} />
			<DateTimeField label="End" bind:value={annEnd} />
			<button onclick={addAnn}>Add announcement</button> <span class="muted">{annMsg}</span>
		</div>
		{#each A as n (n.id)}
			<div class={['note', { done: !n.active }]}>
				<b>{n.active ? 'showing' : n.end && n.end * 1000 < Date.now() ? 'ended' : 'waiting'}</b> · {n.start ? 'from ' + when(n.start) : 'from the start'} · {n.end ? 'until ' + when(n.end) : 'until deleted'} · by {n.by}
				<button class="right" onclick={() => delAnn(n.id)}>Delete</button>
				<div class="text">{n.text}</div>
			</div>
		{:else}<p class="muted">No announcements.</p>{/each}
		</details>
		<details class="sec" data-section="feedback" open={opened.includes('feedback')} ontoggle={(e) => fold('feedback', e.currentTarget.open)}>
		<summary>{@render head('Feedback', `${F.filter((f) => !f.done).length} to do`)}</summary>
		<div class="row">
			<label>Done <select aria-label="feedback done or not" bind:value={fbDoneIs}><option value="no">not done</option><option value="yes">done</option><option value="all">all</option></select></label>
			<label>Reply <select aria-label="feedback replied or not" bind:value={fbReplied}><option value="all">all</option><option value="no">unreplied</option><option value="yes">replied</option></select></label>
			<DateTimeField dateOnly label="From date" bind:value={fbFrom} />
			<DateTimeField dateOnly label="To date" bind:value={fbTo} />
			{#if fbFiltered}<button onclick={() => { fbDoneIs = 'no'; fbReplied = 'all'; fbFrom = fbTo = ''; }}>Clear filters</button>
				<span class="muted" role="status">{fbShown.length} of {F.length}</span>{/if}
		</div>
		{#each fbShown as f (f.id)}
			<div class="note">
				<b>{f.kind}</b> from {f.user} · {never(f.time)}{f.game ? ` · game ${f.game}${f.turn ? ' turn ' + f.turn : ''}` : ''}{f.context ? ' · ' + f.context : ''}
				<label class="right"><input type="checkbox" checked={f.done} onchange={(e) => fbDone(f.id, e.currentTarget.checked)} /> done</label>
				<div class="text">{f.text}</div>
				{#if canGet(f.user)}<button onclick={() => (writing = { to: f.user, feedback: f })}>Reply…</button>{/if}
				{#if f.replied}<span class="muted">replied {when(f.replied)}</span>{/if}
			</div>
		{:else}<p class="muted">{fbFiltered ? 'None match.' : 'Nothing to do.'}</p>{/each}
		</details>
		<details class="sec" data-section="messages" open={opened.includes('messages')} ontoggle={(e) => fold('messages', e.currentTarget.open)}>
		<summary>{@render head('Messages sent', `${S.length}`)}</summary>
		<p class="muted">What admins wrote to one user: <i>Message…</i> in the Users table, <i>Reply…</i> under feedback. Players cannot write back except with Feedback.</p>
		<div class="row">
			<label>Type <select aria-label="type of message" bind:value={type}><option value="all">all</option><option value="reply">reply</option><option value="message">message</option><option value="warning">warning</option></select></label>
			<label>Show <select aria-label="messages to show" bind:value={show}><option value="all">all</option><option value="unread">unread</option><option value="read">read</option></select></label>
			<DateTimeField dateOnly label="From date" bind:value={sentFrom} />
			<DateTimeField dateOnly label="To date" bind:value={sentTo} />
			{#if show !== 'all' || type !== 'all' || sentFrom || sentTo}<button onclick={() => { show = type = 'all'; sentFrom = sentTo = ''; }}>Clear filters</button>
				<span class="muted" role="status">{shown.length} of {S.length}</span>{/if}
		</div>
		{#each shown as m (m.id)}
			<div class="note">
				<b>{m.kind}</b> to {m.to} · {when(m.time)} · by {m.by} · {m.read ? 'read ' + when(m.read) : 'not read yet'}
				{#if m.about}<div class="muted">About: “{m.about}”</div>{/if}
				<div class="text">{m.text}</div>
			</div>
		{:else}<p class="muted">{S.length ? 'None match.' : 'None yet.'}</p>{/each}
		</details>
		{#if writing}<MessageDialog to={writing.to} feedback={writing.feedback} onclose={() => (writing = null)} onsent={sent} />{/if}
	{/if}
</main>

{#snippet limits()}
	<optgroup label="days">{#each [1, 2, 3, 5, 7] as d (d)}<option value={'d' + d}>{d} day{d > 1 ? 's' : ''}</option>{/each}</optgroup>
	<optgroup label="real time (minutes)">{#each [1, 2, 3, 5, 10, 15] as m (m)}<option value={'m' + m}>{m} minute{m > 1 ? 's' : ''}</option>{/each}</optgroup>
{/snippet}

{#snippet head(title: string, count: string)}<h2>{title}</h2>{#if count}<span class="muted">({count})</span>{/if}{/snippet}

<style>
	.ais th, .ais td { padding: 2px 10px 2px 0; text-align: right; }
	.ais th:nth-child(-n + 2), .ais td:nth-child(-n + 2) { text-align: left; }
	.ais thead tr:nth-child(2) th { text-align: right; }
	.wide { overflow-x: auto; }
	h1 { font-size: 1.3em; }
	h2 { font-size: 0.9em; text-transform: uppercase; letter-spacing: 0.06em; color: var(--accent); margin: 0; border: 0; padding: 0; display: inline; }
	.sec { margin: 14px 0; }
	.sec > summary { cursor: pointer; border-bottom: 1px solid var(--border); padding: 6px 0; margin-bottom: 6px; }
	.sec > summary span { margin-left: 8px; }
	td button { white-space: nowrap; }
	.wrap { overflow-x: auto; }
	table { border-collapse: collapse; width: 100%; }
	td, th { border-bottom: 1px solid var(--border); padding: 5px 6px; text-align: left; vertical-align: top; }
	th { color: var(--muted); font-weight: normal; font-size: 0.86em; }
	tr.off td { opacity: 0.5; }
	textarea { width: 100%; box-sizing: border-box; font: inherit; }
	.row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin: 6px 0; }
	.note { border: 1px solid var(--border); border-radius: 8px; padding: 6px 8px; margin: 6px 0; }
	.note.done { opacity: 0.5; }
	.note .text { white-space: pre-wrap; margin-top: 4px; }
	.right { float: right; }
</style>
