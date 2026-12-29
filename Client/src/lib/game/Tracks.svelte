<script lang="ts">
	// The research paths, each a section that folds, with every technology on them: owned, being paid for, available and locked.
	import type { Snippet } from 'svelte';
	import type { Json } from '#lib/api.ts';
	import Fold from './Fold.svelte';
	import type { Game } from './game.svelte.ts';
	import { ICON, pathText, payText, type Path } from './tracks.ts';
	import { nice } from './text.ts';

	let { g, list, at, pays = {}, pay }: {
		g: Game;
		list: Path[];
		/** Where it is shown: each place remembers for itself what is open. */
		at: string;
		/** EDP to be paid now, by technology. */
		pays?: Record<string, number>;
		/** Paying for one of them (those marked `can`). */
		pay?: Snippet<[Json]>;
	} = $props();
	const some = (p: Path) => payText(pays, p.rows.map((t) => t.id));
</script>

{#each list as p (p.id)}
	<Fold {g} id="{at}:{p.id}" start={p.rows.some((t) => t.status === 'in_progress' || pays[t.id] > 0)}>
		{#snippet line()}<h3>{p.label}</h3> <span class="muted">{pathText(p.rows)}</span>{#if some(p)}{' '}<span class="ok">{some(p)}</span>{/if}{/snippet}
		{#each p.rows as t (t.id)}
			<details class="tech {t.status}" data-tech={t.id} open={g.isOpen(`${at}.${t.id}`, pays[t.id] > 0)} ontoggle={(e) => g.fold(`${at}.${t.id}`, e.currentTarget.open, pays[t.id] > 0)}>
				<summary><span class="ti">{ICON[t.status]}</span> {nice(t.id)}
					<span class="muted">level {t.level} · {t.status === 'owned' ? 'owned' : t.status === 'in_progress' ? `${t.paid}/${t.cost} EDP${t.halved ? ' (half price)' : ''}` : t.status === 'available' ? `${t.cost} EDP${t.halved ? ' (half price)' : ''}` : pay ? `locked: needs ${t.needs}` : 'locked'}</span>
					{#if t.status === 'in_progress'}<span class="bar"><span style="width:{Math.min(100, Math.round((100 * t.paid) / t.cost))}%"></span></span>{/if}
					{#if pays[t.id] > 0}<b class="ok">+{pays[t.id]}</b>{/if}
				</summary>
				<div class="muted">{t.effect ? t.effect : ''}
					{#if t.status === 'locked'}Needs {t.needs}. Cost {t.cost} EDP (less with its prerequisite).{:else if t.status === 'owned'}You have this.{:else}Cost {t.cost} EDP{t.base_cost !== t.cost ? ` (normally ${t.base_cost})` : ''}.{/if}</div>
				{#if t.can && pay}{@render pay(t)}{/if}
			</details>
		{/each}
	</Fold>
{/each}

<style>
	.tech { margin: 2px 0; }
	.tech summary { cursor: pointer; }
	.tech.locked summary { opacity: 0.6; }
	.tech.owned .ti { color: var(--ok); }
	.tech.in_progress .ti, .tech.available .ti { color: var(--accent); }
	.bar { display: inline-block; width: 60px; height: 6px; background: var(--border); border-radius: 3px; vertical-align: middle; }
	.bar > span { display: block; height: 100%; background: var(--accent); border-radius: 3px; }
</style>
