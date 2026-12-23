<script lang="ts">
	// The standings when the game is over: everyone's score, revealed.
	import type { Json } from '#lib/api.ts';
	import type { Game } from '../game.svelte.ts';
	import { WHY } from '../text.ts';

	let { g }: { g: Game } = $props();
	const R = $derived(g.view?.result);
	const names = $derived(R ? (R.winners || []).map((w: string) => (R.table.find((r: Json) => r.player === w) || {}).name).filter(Boolean) : []);
</script>

<div class="box end">
	{#if !R}<b>The game is over.</b>{:else}
		<b>The game is over: {names.length ? (names.length === 1 ? `${names[0]} won` : `${names.join(' and ')} share the win`) : 'Nobody won'}.</b>
		<span class="muted">Turn {R.turn}: {WHY[R.reason] || ''}.</span>
		<table>
			<thead><tr class="muted"><th>#</th><th>Empire</th><th>Played by</th><th>Points</th><th>Pop.</th></tr></thead>
			<tbody>
				{#each R.table as r (r.player)}
					<tr class={{ win: r.winner }}><td>{r.place}</td><td><span class="dot" style="background:{r.color}"></span> {r.name}{r.player === g.view.me.id ? ' (you)' : ''}</td>
						<td class="muted">{r.display || r.user || ''}{r.ai_level ? `${r.user ? ', then ' : ''}AI (${r.ai_level})` : ''}{r.note ? ` · ${r.note}` : ''}</td><td>{r.points}</td><td>{r.population}</td></tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>

<style>
	table { width: 100%; border-collapse: collapse; margin-top: 4px; }
	th { text-align: left; font-weight: normal; }
	.win { color: var(--accent); }
	.dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; }
</style>
