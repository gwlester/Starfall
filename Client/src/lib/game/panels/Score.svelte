<script lang="ts">
	// My score during the game, how the game can end, and my secret goals.
	import type { Json } from '#lib/api.ts';
	import { statText } from '../text.ts';
	import type { Game } from '../game.svelte.ts';

	let { g }: { g: Game } = $props();
	const v = $derived(g.view);
	const s = $derived(v?.score);
	const L = $derived(v?.limits || {});
	const stats = $derived(v?.foresight?.statistics as Json[] | null | undefined);
	const cap = $derived(v?.me.capital);
</script>

{#if s}
	<p><b>{s.points} point{s.points === 1 ? '' : 's'}</b>: {s.terran} terran × 3 + {s.sub_terran} sub-terran × 1 · population {s.population} million</p>
	<p class="muted">{L.turns ? `The game ends after turn ${L.turns}` : 'No turn limit'}; most points wins, population breaks ties. You control a planet with your colony on it;
		a conquered one with a warship there; an empty one with any ship there, or with your colony elsewhere at that star and no enemy ships. Others' scores show at the end.</p>
	{#if cap}
		{#if cap.fallen}<p class="err">Your capital fell on turn {cap.fallen}.</p>
		{:else}<p>Capture the Flag: your capital is <b>{cap.carrier ? `travelling on fleet '${g.words!.fleetName(cap.carrier)}'` : `at '${cap.star}' planet ${cap.planet + 1}`}</b>.
			If it is conquered or wiped out (or its fleet destroyed) your empire falls: colonies and ships turn neutral. The last capital standing wins.</p>{/if}
	{/if}
	{#if v.me.target}<p>Your secret target: <b>{g.words!.sideName(v.me.target)}</b> (you win when they are eliminated; nobody else knows)</p>{/if}
	{#if v.guards}<p class="muted">{v.guards.star} guards: {v.guards.state === 'standing' ? `5 neutral dreadnoughts hold ${v.guards.star}; they come back to full strength unless all fall and someone holds the star with a warship` : 'fallen'}.</p>{/if}
	{#each L.win_conditions || [] as w (w.id)}
		<p class="muted">· {w.name}{w.id === 'last_human' ? ': who is left when all other people are out or have left' : ': first to reach it wins'}{w.id === 'terran10' ? ` (you control ${s.terran})` : w.id === 'pop500' ? ` (you have ${s.housed ?? s.population} million${s.housed != null ? ' with room to live' : ''})` : ''}</p>
	{/each}
	{#if stats}
		<h4>What you know of the others</h4>
		{#each stats as r (r.player)}<p data-stat={r.player}><b style="color:{g.colorOf(r.player)}">{g.words!.sideName(r.player)}</b>: {statText(r, v.turn)}.</p>
		{:else}<p class="muted">You know no colony of anybody else.</p>{/each}
	{/if}
{/if}

<style>
	h4 { margin: 10px 0 2px; }
	p { margin: 4px 0; }
</style>
