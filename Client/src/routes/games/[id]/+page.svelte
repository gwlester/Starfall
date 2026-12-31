<script lang="ts">
	// One game's lobby details: seats, joining (race and entry point), changing your choice, start, leave, delete,
	// letting a player back in.
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { api, errorText, type Json } from '#lib/api.ts';
	import { RACE_MODES, recordText, when, type Ident } from '#lib/lobby.ts';
	import GameSettings from '#lib/components/GameSettings.svelte';
	import { ART_SETS } from '#lib/art/sets.js';
	import DescriptionEditor from '#lib/components/DescriptionEditor.svelte';
	import Markdown from '#lib/components/Markdown.svelte';
	import { MOST, count } from '#lib/markdown.ts';
	import PlayerPicker from '#lib/components/PlayerPicker.svelte';
	import RulePicker from '#lib/components/RulePicker.svelte';
	import IdentPicker from '#lib/components/IdentPicker.svelte';

	const gid = $derived(page.params.id as string);
	let g = $state<Json | null>(null), opts = $state<Json | null>(null), msg = $state(''), info = $state(''), error = $state('');
	let joins = $state<Record<number, { ident: Ident; entry: string }>>({});
	let mine = $state<{ ident: Ident; entry: string }>({ ident: { race: null }, entry: '' });
	let empty = $state('ai');
	let draft = $state<string | null>(null);                           // the description while its creator changes it
	const own = $derived(!!g && g.creator === app.me.name);
	async function describe(description: string, ask?: string) {
		if (ask && !confirm(ask)) return;
		const r = await api(`/api/games/${gid}/description`, { description });
		if (!r.ok) { msg = errorText(r); return; }
		msg = '';
		draft = null;
		await load();
	}
	/** The optional rules while the creator changes them: possible as long as nobody else has a seat. */
	let picking = $state<{ rules: string[]; sharing: boolean } | null>(null);
	const alone = $derived(!!g && !g.seats.some((s: Json) => s.user && s.user !== g!.creator));
	async function saveRules() {
		const r = await api(`/api/games/${gid}/rules`, { optional_rules: picking!.rules, shared_research: picking!.sharing });
		if (!r.ok) { msg = errorText(r); return; }
		msg = '';
		picking = null;
		await load();
	}
	let asking = $state<{ name: string; display: string }[] | null>(null);       // who is invited, while the creator changes it
	async function invite() {
		const r = await api(`/api/games/${gid}/invited`, { invited: asking!.map((p) => p.name) });
		if (!r.ok) { msg = errorText(r); return; }
		msg = '';
		asking = null;
		await load();
	}
	const code = $derived(page.url.searchParams.get('code'));          // from a copied invitation link (R44-5)
	let copied = $state(''), shareBox = $state(false);
	const canShare = typeof navigator !== 'undefined' && 'share' in navigator;
	const freeSeats = $derived(g ? g.seats.filter((s: Json) => !s.user && s.kind === 'open').length : 0);
	const link = $derived(g ? location.origin + resolve('/games/[id]', { id: g.id }) + (g.invite_code ? `?code=${encodeURIComponent(g.invite_code)}` : '') : '');
	const inviteText = $derived(g ? `Join me in "${g.name}", a game of Sun Barons: ${link}` : '');
	async function copyLink() {
		try {
			await navigator.clipboard.writeText(link);
			copied = 'Link copied. Paste it into an email or message to a friend.';
		} catch {
			shareBox = true;                                          // no clipboard (a plain http address): show it to copy by hand
			copied = 'Copy the link below.';
		}
	}
	async function share() {
		try { await navigator.share({ title: g!.name, text: inviteText, url: link }); } catch { /* closed */ }
	}

	async function load() {
		const r = await api(`/api/games/${gid}`);
		if (r.error) { error = r.error; return; }
		g = r;
		opts = opts || (await api('/api/options'));
		joins = {};
		for (const s of r.seats) joins[s.seat] = { ident: { race: null, color: '#e8b4a0' }, entry: '' };
		const me = r.seats.find((s: Json) => s.user === app.me.name);
		if (me) mine = { ident: { race: me.race || null, name: me.human_name || '', color: me.color || '#e8b4a0' }, entry: me.entry ? String(me.entry) : '' };
	}
	$effect(() => { void gid; void app.dev; load(); });
	// Waiting in a real-time game: who came, left, or that it started. Only the game: what is being picked stays.
	let seen = app.waitChanged;
	$effect(() => {
		if (app.waitChanged === seen) return;
		seen = app.waitChanged;
		api(`/api/games/${gid}`, undefined, { background: true }).then((r) => { if (!r.error) g = r; }, () => {});
	});

	const pickRace = $derived(g?.race_choice === 'pick');
	const pickEntry = $derived(g?.side_choice === 'pick');
	const entryNums = $derived(Array.from({ length: g?.map?.entries || 4 }, (_, i) => i + 1));
	const takenRaces = $derived(g?.shared_races ? [] : g?.taken?.races || []);
	const identOut = (i: Ident) => (i.race === 'human' ? { race: 'human', name: i.name, color: i.color } : { race: i.race || null });
	async function act(path: string, body: unknown, confirmText?: string) {
		if (confirmText && !confirm(confirmText)) return;
		const r = await api(`/api/games/${gid}/${path}`, body);
		if (!r.ok) { msg = errorText(r); return; }
		msg = info = '';
		if (r.away) info = `${r.away === 1 ? 'One player was' : `${r.away} players were`} not on the site and lost their seat${r.away === 1 ? '' : 's'}. The game waits for others to join.`;
		if (path === 'join' || path === 'leave') app.joined++;
		if (path === 'delete') await goto(resolve('/'));
		else await load();
	}
	const canJoin = (s: Json) => g.status === 'lobby' && !g.me && !s.user && (s.kind === 'open' || (s.kind === 'invite' && s.invite === app.me.name));
	const isMine = (s: Json) => s.user === app.me.name;
	const seatWho = (s: Json) => (s.kind === 'ai' ? `AI (${s.ai_level})` : s.user ? s.display || s.user : s.kind === 'invite' ? `waiting for ${s.invite_display || s.invite}` : 'open');
</script>

<main>
	<p><a href={resolve('/')}>← Games</a></p>
	{#if error}
		<p class="err">{error}</p>
	{:else if g && opts}
		<h1 class="title">{g.name}</h1>
		<div class="card">
			<span class="muted">Created by {g.creator} on {when(g.created)} · {g.visibility === 'invite' ? 'invitation only' : 'public'} · races: {RACE_MODES[g.race_choice]} · entry points: {g.side_choice === 'random' ? 'assigned at random at the start' : 'chosen by each player'}{g.status === 'lobby' && g.auto_start ? ' · starts by itself when every seat is taken' : ''}</span><br />
			{#if g.delete_at}<span class="muted" data-testid="delete-at">{g.status === 'finished' ? 'Finished games are kept 90 days: this one is deleted' : 'Deleted if it has not started'} on {new Date(g.delete_at * 1000).toLocaleDateString()}.</span><br />{/if}
			<GameSettings settings={g.settings} map={g.map} gid={g.id} />
			{#if g.art_set === 'any'}<br /><span class="muted">Look: Account look (each player's own)</span>{:else if g.art_set}<br /><span class="muted">Look: {g.art_name ?? ART_SETS.find((a) => a.id === g.art_set)?.name ?? g.art_set} <a href={resolve('/art') + '?set=' + g.art_set}>samples</a></span>{/if}
			{#if own && g.status === 'lobby'}
				<div data-rules>
				{#if picking}
					<RulePicker O={opts} bind:rules={picking.rules} bind:sharing={picking.sharing} />
					{#if msg}<div class="err" role="alert">{msg}</div>{/if}
					<div class="row"><button class="primary" onclick={saveRules}>Save the rules</button> <button onclick={() => { picking = null; msg = ''; }}>Cancel</button></div>
				{:else if alone}
					<div class="row"><button onclick={() => (picking = { rules: [...g!.settings.optional_rules], sharing: !!g!.settings.shared_research })}>Change the optional rules</button>
						<span class="muted">possible until another player joins</span></div>
				{:else}<div class="muted">Another player has joined, so the optional rules can no longer be changed.</div>{/if}
				</div>
			{/if}
		</div>

		{#if g.description || draft !== null || (own && g.status === 'lobby')}
			<h2>Description</h2>
			<div class="card" data-description>
				{#if draft !== null}
					<DescriptionEditor bind:value={draft} />
					<div class="row"><button class="primary" disabled={count(draft) > MOST} onclick={() => describe(draft!)}>Save the description</button>
						<button onclick={() => (draft = null)}>Cancel</button>
						{#if g.seats.some((s: Json) => s.user && s.user !== g!.creator)}<span class="muted">Players who have joined get an announcement.</span>{/if}</div>
				{:else}
					{#if g.description}<Markdown text={g.description} />{:else}<p class="muted">None yet. Tell players what they should know before they join.</p>{/if}
					{#if own && g.status === 'lobby'}<div class="row"><button onclick={() => (draft = g!.description)}>{g.description ? 'Edit the description' : 'Write a description'}</button></div>
					{:else if g.description && app.can('admin')}<div class="row"><button onclick={() => describe('', 'Remove this description? Its creator is told.')}>Remove the description</button></div>{/if}
				{/if}
			</div>
		{/if}

		<h2>Seats</h2>
		{#if g.status === 'lobby' && g.deadline_minutes && g.auto_start}
			<p class="muted" data-testid="stay">A real-time game: it starts the moment its last seat is taken, so stay on the site after you join. Whoever is not here then loses their seat, and the game waits for someone else.{#if g.here}{' '}On the site now: {g.here} of the {g.seats.filter((s: Json) => s.user).length} who joined.{/if}</p>
		{/if}
		<div class="cards">
		{#each g.seats as s (s.seat)}
			<div class="card">
				Seat {s.seat + 1}: {#if s.user}<b>{seatWho(s)}</b>{isMine(s) ? ' (you)' : ''}{:else}{seatWho(s)}{/if}
				{#if isMine(s)}
					· <span style:color={s.color || null}>{s.side || (pickRace ? 'race: any free one' : 'race given at the start')}</span>{s.entry ? ` · entry point ${s.entry}` : ''}
				{:else if s.user && s.chosen}<span class="muted"> · side chosen</span>{/if}
				{#if g.records?.[s.seat]}<div class="muted" data-record>{recordText(g.records[s.seat])}</div>{/if}

				{#if canJoin(s)}
					<div class="row">
						{#if pickRace}<IdentPicker sides={opts.sides} taken={takenRaces} bind:value={joins[s.seat].ident} />{/if}
						{#if pickEntry}
							<select aria-label="entry point" bind:value={joins[s.seat].entry}>
								<option value="">entry point: any</option>
								{#each entryNums as e (e)}<option value={String(e)} disabled={g.taken.entries.includes(e)}>entry point {e}{g.taken.entries.includes(e) ? ' (taken)' : ''}</option>{/each}
							</select>
						{/if}
						<button class="primary" onclick={() => act('join', { code, seat: s.seat, entry: joins[s.seat].entry ? +joins[s.seat].entry : null, identity: pickRace ? identOut(joins[s.seat].ident) : null })}>Take this seat</button>
					</div>
				{/if}
				{#if isMine(s) && g.status === 'lobby' && (pickRace || pickEntry)}
					<div class="row">
						{#if pickRace}<IdentPicker sides={opts.sides} taken={takenRaces} bind:value={mine.ident} />{/if}
						{#if pickEntry}
							<select aria-label="entry point" bind:value={mine.entry}>
								<option value="">entry point: any</option>
								{#each entryNums as e (e)}<option value={String(e)} disabled={g.taken.entries.includes(e) && String(e) !== mine.entry}>entry point {e}</option>{/each}
							</select>
						{/if}
						<button onclick={() => act('identity', { entry: mine.entry ? +mine.entry : null, identity: pickRace ? identOut(mine.ident) : null })}>Save my choice</button>
					</div>
				{/if}
			</div>
		{/each}
		</div>

		{#if g.status === 'lobby' && g.asked && !g.me}
			<p class="due" data-testid="asked">{g.creator} invites you to this game. {g.seats.some(canJoin) ? 'The first to take the open seats get in.' : 'All its seats are taken now. If somebody leaves, you can still join.'}</p>
		{/if}
		{#if g.status === 'lobby' && own}
			<div class="card" data-testid="invited">
				<b>Invited players</b> <span class="muted">(the first to take the open seats get in; there can be more of them than seats)</span>
				{#if asking}
					<PlayerPicker bind:value={asking} />
					<div class="row"><button class="primary" onclick={invite}>Save</button><button onclick={() => (asking = null)}>Cancel</button></div>
				{:else}
					<div class="muted">{g.invited?.length ? g.invited.map((p: Json) => p.display + (g!.seats.some((s: Json) => s.user === p.name) ? ' (joined)' : '')).join(', ') : 'nobody yet'}</div>
					<div class="row"><button onclick={() => (asking = [...(g!.invited || [])])}>Invite players</button></div>
				{/if}
			</div>
		{/if}
		{#if g.status === 'lobby' && g.me && freeSeats && (g.visibility === 'public' || g.invite_code)}
			<div class="card invite" data-testid="invite">
				<b>Invite a friend</b> <span class="muted">({freeSeats} open seat{freeSeats === 1 ? '' : 's'}{g.visibility === 'invite' ? '; the link lets its holder take one' : ''})</span>
				<div class="row">
					<button onclick={copyLink}>Copy invitation link</button>
					{#if canShare}<button onclick={share}>Share…</button>{/if}
					<a href={`mailto:?subject=${encodeURIComponent('Join me in a game of Sun Barons')}&body=${encodeURIComponent(inviteText)}`}>Email…</a>
				</div>
				{#if copied}<div class="muted" role="status">{copied}</div>{/if}
				{#if shareBox}<input readonly value={link} aria-label="invitation link" onfocus={(e) => e.currentTarget.select()} />{/if}
				{#if g.can_manage && g.visibility === 'invite'}
					<div class="row muted">Link code: <button onclick={() => act('code', { action: 'new' }, 'Make a new link? Links already sent stop working.')}>New link</button>
						<button onclick={() => act('code', { action: 'off' }, 'Turn the link off? Only invited players can join then.')}>Turn the link off</button></div>
				{/if}
			</div>
		{:else if g.status === 'lobby' && g.can_manage && g.visibility === 'invite' && !g.invite_code}
			<div class="row muted">The invitation link is off. <button onclick={() => act('code', { action: 'new' })}>Turn it on</button></div>
		{/if}
		{#if g.status === 'lobby'}
			<div class="row">
				{#if g.me}<button onclick={() => act('leave', {})}>Leave this game</button>{/if}
				{#if g.can_manage}
					<select aria-label="empty seats" bind:value={empty}>
						<option value="ai">empty seats become AI (balanced)</option>
						<option value="drop">drop empty seats</option>
					</select>
					<button class="primary" onclick={() => act('start', { empty }, 'Start the game now? Nobody can join after this.')}>Start the game</button>
					<button onclick={() => act('delete', {}, 'Delete this game for everyone?')}>Delete</button>
				{/if}
			</div>
		{:else}
			{#if g.me}<div class="row"><a href={resolve('/play/[id]', { id: g.id })}>Play →</a></div>{/if}
			{#if g.left?.length}
				<h2>Players who left</h2>
				{#each g.left as l (l.player)}
					<div class="card"><b>{l.display || l.user}</b> {l.how === 'resigned' ? 'resigned' : 'was removed (missed the time limit)'} on turn {l.turn}
						{#if l.rejoin}<span class="muted"> · cannot come back: {l.rejoin}</span>
						{:else}<button onclick={() => act('readmit', { player: l.player }, 'Let this player back in? They take over their empire again.')}>Let back in</button>{/if}
					</div>
				{/each}
			{/if}
			{#if g.can_manage}<div class="row"><button onclick={() => act('delete', {}, 'Delete this game for everyone?')}>Delete</button></div>{/if}
		{/if}
		{#if app.can('creator')}<div class="row"><a class="button" href={resolve('/create') + '?copy=' + g.id} data-testid="copy">Create a game like this one</a> <span class="muted">{own ? 'the same settings and players' : 'the same settings'}; you can change them first</span></div>{/if}
		{#if info}<div class="due" role="status">{info}</div>{/if}
		{#if msg && !picking}<div class="err" role="alert">{msg}</div>{/if}
	{:else}
		<p class="muted">Loading…</p>
	{/if}
</main>

<style>
	.invite input { width: 100%; margin-top: 6px; }
</style>
