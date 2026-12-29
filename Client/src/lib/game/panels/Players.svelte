<script lang="ts">
	// Me, the players I have met (with my private name and color for them), and how many I have not met.
	import type { Json } from '#lib/api.ts';
	import { errorText } from '#lib/api.ts';
	import type { Game } from '../game.svelte.ts';
	import { ADV, nice } from '../text.ts';
	import Emblem from '../Emblem.svelte';

	let { g }: { g: Game } = $props();
	const P = $derived(g.view?.players || []);
	const me = $derived(P.find((p: Json) => p.me));
	const met = $derived(P.filter((p: Json) => p.met && !p.me));
	const unmet = $derived(P.filter((p: Json) => !p.met));
	const over = $derived(!!g.view?.me.left || g.view?.phase === 'finished');
	const open = (p: Json) => !g.view.markets.out.includes(p.id);
	const edits: Record<string, { name: string; color: string }> = $state({});
	const cur = (p: Json) => edits[p.id] || { name: p.side_name, color: p.color };
	const set = (p: Json, k: 'name' | 'color', x: string) => (edits[p.id] = { ...cur(p), [k]: x });

	const foretold = (f: { techs: string[]; paying: Record<string, number> }) => `Has ${f.techs.map(nice).join(', ') || 'no technology yet'}.`
		+ (Object.keys(f.paying).length ? ` Pays for ${Object.entries(f.paying).map(([t, n]) => `${nice(t)} (${n} EDP so far)`).join(', ')}.` : '');

	async function save(p: Json, reset = false) {
		const body: Json = { player: p.id };
		if (!reset) Object.assign(body, cur(p));
		const r = await g.call('label', body);
		if (r.ok) {
			delete edits[p.id];
			await g.load();
			g.say('Saved. Only you see this name and color.');
		} else g.say(errorText(r), true);
	}
</script>

{#if me}
	<div><Emblem race={me.human ? 'human' : me.race} color={g.colorOf(me.id)} /> <b>{me.side_name}</b> <span class="muted">(you{me.human ? ', Human' : ''})</span></div>
	{#if g.view.me.advantage_text}<div class="muted">Your advantage: {g.view.me.advantage_text}</div>{/if}
{/if}
{#each met as p (p.id)}
	<div class="pl" data-player={p.id}>
		<Emblem race={p.human ? 'human' : p.race} color={g.colorOf(p.id)} /> <b>{p.side_name}</b>
		<span class="muted">{p.labelled ? `your name for ${p.real_name}` : p.human ? 'Humans' : 'race'}{p.ai ? ' · AI' : ''}{p.status !== 'active' ? ' · ' + p.status : ''}{p.advantage ? ` · advantage: ${ADV[p.advantage] || p.advantage}` : ''}</span>
		<div class="muted met">{#if p.met_turn != null}First met on turn {p.met_turn}{#if p.met_star}{' '}at <button class="link" onclick={() => g.openStar(p.met_star)}>{p.met_star}</button>{/if}.{:else}Met before this game recorded where (see History).{/if}</div>
		{#if g.view.foresight?.foretold?.[p.id]}
			<div class="muted" data-foretold>{foretold(g.view.foresight.foretold[p.id])}</div>
		{/if}
		{#if g.view.markets && p.status === 'active'}
			<div class="met" data-market><label><input type="checkbox" checked={g.orders.markets[p.id] ?? open(p)} disabled={over} onchange={(e) => g.orders.setMarket(p.id, e.currentTarget.checked, open(p))} /> May trade at my colonies</label>
				{#if p.id in g.orders.markets}<span class="ok">from next turn {open(p) ? 'no longer' : 'again'}</span>{/if}
				{#if g.view.markets.by.includes(p.id)}<div class="muted">Does not let your traders in.</div>{/if}</div>
		{/if}
		<div class="row">
			<input aria-label="Your private name for them" maxlength="24" value={cur(p).name} oninput={(e) => set(p, 'name', e.currentTarget.value)} />
			<input aria-label="Your private color for them" type="color" value={cur(p).color} oninput={(e) => set(p, 'color', e.currentTarget.value)} />
			<button onclick={() => save(p)}>Save</button>
			{#if p.labelled}<button title="Back to their own name and color" onclick={() => save(p, true)}>Reset</button>{/if}
		</div>
	</div>
{/each}
<p class="muted">{unmet.length ? `${unmet.length} player${unmet.length > 1 ? 's' : ''} not met yet.` : 'You have met everyone.'} Names and colors you give others are seen only by you.</p>

<style>
	.pl { margin: 8px 0; }
	.row { display: flex; gap: 6px; align-items: center; margin-top: 3px; }
	.row input:not([type='color']) { width: 9em; }
	input[type='color'] { width: 36px; height: 30px; padding: 0; }
	.met { font-size: 0.92em; }
	.link { background: none; border: 0; padding: 0; font: inherit; color: var(--accent); cursor: pointer; text-decoration: underline; }
</style>
