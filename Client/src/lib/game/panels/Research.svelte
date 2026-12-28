<script lang="ts">
	// The research tracks: owned, being paid for, available and locked techs.
	import type { Game } from '../game.svelte.ts';
	import { SPECIES, nice, plagueText } from '../text.ts';

	let { g }: { g: Game } = $props();
	const R = $derived(g.view?.research);
	const TRACKS = [['ship_speed', 'Ship speed'], ['warships', 'Warships'], ['defense', 'Defense'], ['industry', 'Industry'], ['shipboard', 'Shipboard'], ['life_support', 'Life support'], ['agriculture', 'Agriculture'], ['terraforming', 'Terraforming'], ['harvesting', 'Star harvesting'], ['gates', 'Wormholes and gates'], ['interdiction', 'Interdiction'], ['stealth', 'Stealth'], ['sensors', 'Sensors'], ['foresight', 'Foresight'], ['deception', 'Deception'], ['medicine', 'Medicine'], ['bioweapons', 'Bioweapons'], ['projects', 'Plague projects']];
	// (games begun before the paths were split have these two)
	const OLD = [['weapons', 'Weapons'], ['technology', 'Technology']];
	const ICON: Record<string, string> = { owned: '✓', in_progress: '◐', available: '○', locked: '✕' };
	const open = new Set<string>();
</script>

{#if !R}<p class="muted">None</p>{:else}
	<p class="muted">{R.owned.length} owned.{R.conquered_techs?.length ? ` Usable at conquered colonies, research half price: ${R.conquered_techs.map(nice).join(', ')}.` : ''}</p>
	{#if g.view.plagues?.hand.length}
		<h3>Plagues you hold</h3>
		<ul data-plagues>{#each g.view.plagues.hand as p (p.id)}<li>{plagueText(p)}</li>{/each}</ul>
		<p class="muted">Bring any ship to a star where they live, open the star and choose <b>Release</b>.</p>
	{/if}
	{#if g.view.plagues && Object.keys(g.view.plagues.chance).length}
		<p class="muted">Chance that a project works now: {Object.entries(g.view.plagues.chance).map(([k, n]) => `${SPECIES[k] || k} ${n}%`).join(', ')}.</p>
	{/if}
	{#each [...OLD, ...TRACKS] as [tr, label] (tr)}
		{#if R.tracks?.[tr]}
			<h3>{label}</h3>
			{#each R.tracks[tr] as t (t.id)}
				<details class="tech {t.status}" open={open.has(t.id)} ontoggle={(e) => (e.currentTarget.open ? open.add(t.id) : open.delete(t.id))}>
					<summary><span class="ti">{ICON[t.status]}</span> {nice(t.id)}
						<span class="muted">level {t.level} · {t.status === 'owned' ? 'owned' : t.status === 'in_progress' ? `${t.paid}/${t.cost} EDP` : t.status === 'available' ? `${t.cost} EDP${t.halved ? ' (half price)' : ''}` : 'locked'}</span>
						{#if t.status === 'in_progress'}<span class="bar"><span style="width:{Math.min(100, Math.round((100 * t.paid) / t.cost))}%"></span></span>{/if}
					</summary>
					<div class="muted">{t.effect ? t.effect : ''}
						{#if t.status === 'locked'}Needs {t.needs}. Cost {t.cost} EDP (less with its prerequisite).{:else if t.status === 'owned'}You have this.{:else}Cost {t.cost} EDP{t.base_cost !== t.cost ? ` (normally ${t.base_cost})` : ''}.{/if}</div>
				</details>
			{/each}
		{/if}
	{/each}
{/if}

<style>
	ul { margin: 2px 0; padding-left: 20px; }
	h3 { margin: 10px 0 2px; }
	.tech { margin: 2px 0; }
	.tech summary { cursor: pointer; }
	.tech.locked summary { opacity: 0.6; }
	.tech.owned .ti { color: var(--ok); }
	.tech.in_progress .ti, .tech.available .ti { color: var(--accent); }
	.bar { display: inline-block; width: 60px; height: 6px; background: var(--border); border-radius: 3px; vertical-align: middle; }
	.bar > span { display: block; height: 100%; background: var(--accent); border-radius: 3px; }
</style>
