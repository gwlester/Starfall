<script lang="ts">
	// Move ships between the fleets that share a place, and name the fleets: drag a ship type onto another fleet, or tap it then tap a fleet.
	// Applied at once (any turn), so the new fleets can be given orders straight away.
	import { untrack } from 'svelte';
	import { errorText, type Json } from '#lib/api.ts';
	import type { Game } from './game.svelte.ts';
	import { coord, nice, placeStar } from './text.ts';
	import { boatsText, deckOf } from './production.ts';
	import Pic from './Pic.svelte';
	import { fillUp, idMaker, moveShips, renames, reorgOrders, type Column, type NewName } from './manage.ts';
	import Ask from '#lib/components/Ask.svelte';

	let { g, fleetId, onclose }: { g: Game; fleetId: string; onclose: () => void } = $props();
	// a snapshot of the fleets when the dialog opens
	const start = untrack(() => {
		const v = g.view, sel = g.words!.fleetOf(fleetId), keyOf = (f: Json) => f.at || (f.pos ? f.pos.join(',') : 'offmap');
		return {
			v,
			where: sel.at ? 'at ' + placeStar(sel.at) : sel.pos ? 'at ' + coord(sel.pos) : 'waiting to enter at ' + coord(v.me.entry),
			cols: g.mine.filter((f: Json) => !f.phantom && keyOf(f) === keyOf(sel)).map((f: Json) => ({ id: f.id, name: f.name, was: f.name, orig: { ...f.ships }, ships: { ...f.ships } })) as Column[]
		};
	});
	const v = start.v, where = start.where;
	let cols = $state<Column[]>(start.cols);
	let n = $state(1), all = $state(false), picked = $state<{ i: number; t: string } | null>(null), err = $state(''), busy = $state(false);
	const total = (c: Column) => Object.values(c.ships).reduce((a, b) => a + b, 0);

	/** A move of a few patrol boats onto a carrier with room for more: fill it? */
	let filling = $state<{ from: number; to: number; n: number; best: number } | null>(null);
	function move(from: number, t: string, to: number | 'new') {
		const k = all ? cols[from].ships[t] : Math.max(1, n), best = fillUp(cols, from, t, to, k);
		picked = null;
		if (best) filling = { from, to: to as number, n: k, best };
		else cols = moveShips(cols, from, t, to, k);
	}
	const fillRoom = $derived(filling ? deckOf(cols[filling.to].ships) - (cols[filling.to].ships.patrol_boat || 0) : 0);
	function fill(k: number) {
		cols = moveShips(cols, filling!.from, 'patrol_boat', filling!.to, k);
		filling = null;
	}
	function dropOn(to: number | 'new', e: DragEvent) {
		e.preventDefault();
		const [i, t] = (e.dataTransfer?.getData('text/plain') || '').split('|');
		if (t) move(+i, t, to);
	}
	/** A tap on a fleet drops the picked ships there, also on its name (which else is there to be changed). */
	function tapCol(to: number | 'new', e: MouseEvent) {
		const el = e.target as HTMLElement;
		if (picked && !el.closest('.chip') && !(el.closest('input') && to !== 'new' && !cols[to].id)) move(picked.i, picked.t, to);
	}
	const newId = idMaker(v.me.id);
	/** Names for fleets, one after the other. Returns what is wrong, or ''. */
	async function give(names: NewName[]): Promise<string> {
		for (const x of names) {
			const r = await g.call('rename', x);
			if (!r.ok) return errorText(r);
		}
		return '';
	}
	async function apply() {
		const ords = reorgOrders(cols, newId), here = new Set(cols.map((c) => c.id));
		const { bad, aside, after } = renames(cols, ords, g.mine.filter((f: Json) => !here.has(f.id)).map((f: Json) => f.name));
		if (bad) return void (err = bad);
		if (!ords.length && !after.length) return onclose();
		busy = true;
		err = await give(aside);
		const r = err || !ords.length ? { dropped: 0 } : await g.regroup(ords);
		if (r.error) err = r.error;
		if (err) await give(aside.map((x) => ({ ...x, name: cols.find((c) => c.id === x.fleet_id)!.was! })));      // as they were
		const late = err ? '' : await give(after);
		if (aside.length || after.length) await g.refreshView();
		busy = false;
		if (err) return;
		if (late) {                                                    // the ships have moved: what is shown here is no longer so
			g.say(late, true);
			return onclose();
		}
		g.say((ords.length ? 'Fleets reorganized.' : after.length > 1 ? 'Fleets renamed.' : `Renamed to '${after[0].name}'.`) + (r.dropped ? ` ${r.dropped} planned order${r.dropped > 1 ? 's' : ''} for fleets that no longer exist ${r.dropped > 1 ? 'were' : 'was'} dropped.` : ''));
		onclose();
	}
</script>

<div class="overlay" role="presentation" onclick={(e) => e.target === e.currentTarget && onclose()}>
	<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="mgTitle">
		<h2 id="mgTitle">Manage fleets {where}</h2>
		<p class="muted">Drag a ship type onto another fleet, or tap a ship type then tap a fleet. To rename a fleet, change its name. All ships in a fleet move at {g.view.game?.options?.optional_rules?.some((r: string) => r === 'L_trade' || r === 'N_ship_speeds') ? `the speed of the slowest (warships: ${v.me.speed})` : `your current speed (${v.me.speed})`}.
			Changes apply right away, so you can give the new fleets orders straight after.{cols.some((c) => c.id && g.mine.find((f: Json) => f.id === c.id)?.loads) ? ' When transports are moved, the fullest go first.' : ''}{cols.some((c) => c.id && g.mine.find((f: Json) => f.id === c.id)?.damage) ? ' When damaged ships are moved, the most damaged go first.' : ''}</p>
		<div class="row">Move <input type="number" min="1" bind:value={n} aria-label="Ships to move at a time" style="width:4em" /> ships at a time
			<label><input type="checkbox" bind:checked={all} /> all of that type</label></div>
		<div class="cols">
			{#each cols as c, i (c.id ?? 'new' + i)}
				<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
				<div class={['col', { empty: total(c) === 0 }]} data-col={c.id ?? 'new'} ondragover={(e) => e.preventDefault()} ondrop={(e) => dropOn(i, e)} onclick={(e) => tapCol(i, e)}>
					{#if c.id && !total(c)}<b>{c.was}</b>{:else}<input class="nm" placeholder={c.id ? c.was : 'New fleet name'} aria-label={c.id ? `Name of fleet '${c.was}'` : 'New fleet name'} maxlength="30" bind:value={c.name}
						onmousedown={(e) => { if (picked && c.id) e.preventDefault(); }} />{/if} <span class="muted">{total(c)}</span>
					{#each Object.entries(c.ships).filter(([, k]) => k > 0) as [t, k] (t)}
						<button class={['chip', { pk: picked?.i === i && picked?.t === t }]} draggable="true"
							ondragstart={(e) => e.dataTransfer?.setData('text/plain', i + '|' + t)} onclick={() => (picked = { i, t })}><Pic ship={t} color={g.colorOf(v.me.id)} /> {k} {nice(t.replace('_cet', ''))}</button>
					{/each}
					{#if boatsText(c.ships)}<span class="muted boats" data-boats>{boatsText(c.ships)}</span>{/if}
				</div>
			{/each}
			<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
			<div class="col new" data-col="add" ondragover={(e) => e.preventDefault()} ondrop={(e) => dropOn('new', e)} onclick={(e) => tapCol('new', e)}>+ New fleet<br /><span class="muted">drop or tap here</span></div>
		</div>
		{#if err}<p class="err" role="alert">{err}</p>{/if}
		<button class="primary" data-apply disabled={busy} onclick={apply}>Apply now</button> <button onclick={onclose}>Cancel</button>
	</div>
</div>
{#if filling}
	<Ask title="Fill the carrier?" onclose={() => (filling = null)}
		answers={[{ say: filling.best === fillRoom ? `Fill it: move ${filling.best}` : `Move all ${filling.best}`, run: () => fill(filling!.best) }, { say: `Move just ${filling.n}`, run: () => fill(filling!.n) }]}>
		There is room for {fillRoom} more patrol boats, and you are moving {filling.n} of {cols[filling.from].ships.patrol_boat}.
	</Ask>
{/if}

<style>
	.overlay { position: fixed; inset: 0; background: #0009; z-index: 50; display: flex; align-items: center; justify-content: center; }
	.dlg { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; width: min(760px, 96vw); max-height: 92vh; overflow: auto; }
	h2 { margin: 0 0 6px; font-size: 1.1em; }
	.cols { display: flex; gap: 8px; flex-wrap: wrap; margin: 10px 0; }
	.col { min-width: 130px; min-height: 90px; border: 1px dashed var(--border); border-radius: 8px; padding: 6px; display: flex; flex-direction: column; gap: 4px; align-items: flex-start; }
	.boats { max-width: 170px; font-size: 0.85em; }
	.col.empty { opacity: 0.6; }
	.col.new { align-items: center; justify-content: center; text-align: center; color: var(--accent); cursor: pointer; }
	.chip { cursor: grab; padding: 4px 8px; background: var(--panel); color: var(--text); }      /* the looks draw ships to be seen on the panel, not on a button */
	.chip.pk { outline: 2px solid var(--accent); }
	.nm { width: 9em; font-weight: 600; }
	.row { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
</style>
