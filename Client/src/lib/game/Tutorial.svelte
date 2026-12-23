<script lang="ts">
	// The tutorial's coach: says what to do, highlights where, checks each click at once and moves on when the step
	// is done (the server has the final word on steps that change the game).
	import { untrack } from 'svelte';
	import type { Game } from './game.svelte.ts';
	import { SERVER_CHECKED, judge, selectors, type Step } from './tutorial.ts';

	let { g, tab }: { g: Game; tab: string } = $props();
	const o = $derived(g.orders);
	const T = $derived(g.view?.game?.tutorial);
	const step = $derived<Step | null>(T && T.step < T.steps.length ? T.steps[T.step] : null);
	let before = $state<Record<string, unknown>>({});
	let hint = $state(''), busy = $state(false), small = $state(false);
	let tried = '', prevDo = '';

	// A new step: remember the moves already given, so only new clicks are judged.
	const stepId = $derived(step?.id);          // a primitive: the view refreshing does not count as a new step
	$effect(() => {
		const id = stepId;
		untrack(() => {
			before = { ...o.moves }; hint = ''; tried = ''; void id;
			// a star's card has been seen; it would cover the stars the next step needs
			if (prevDo === 'open_star' && ['move', 'select_fleet', 'split', 'merge', 'open_star'].includes(step?.do ?? '')) g.starSel = null;
			prevDo = step?.do ?? '';
		});
	});

	const verdict = $derived(step ? judge(step, { v: g.view, selected: g.selected, starSel: g.starSel, tab, moves: o.moves, debarks: o.debarks, before, standing: o.standing, fstand: o.fstand }) : null);

	$effect(() => {
		const vd = verdict;
		if (!vd || !step) return;
		untrack(() => {
			if (vd.hint) hint = vd.hint;
			for (const id of vd.revert || []) {
				if (before[id] === undefined) o.cancelMove(id);
				else o.moveTo(id, before[id] as never);
			}
			if (vd.done) {
				hint = '';
				if (SERVER_CHECKED.includes(step.do) && o.status !== 'saved') return;
				const key = `${step.id}|${o.ver}|${g.view.turn}`;
				if (key !== tried) { tried = key; go(); }
			}
		});
	});
	// moves and landings go on once they are saved
	$effect(() => { if (o.status === 'saved' && verdict?.done && step && SERVER_CHECKED.includes(step.do)) untrack(() => { const key = `${step.id}|${o.ver}|${g.view.turn}`; if (key !== tried) { tried = key; go(); } }); });

	async function go() {
		if (!step || busy) return;
		busy = true;
		const r = await g.call('tutorial_next', { step: step.id });
		busy = false;
		if (r.ok) await g.refreshView();
		else hint = (r.errors || [r.error]).join('; ');
	}

	// The highlight: re-applied often, since panels and the map redraw.
	$effect(() => {
		const sels = step && g.view ? selectors(g.view, step) : [];
		const paint = () => {
			const want = new Set<Element>();
			for (const s of sels) document.querySelectorAll(s).forEach((e) => want.add(e));
			document.querySelectorAll('.tut-hi').forEach((e) => { if (!want.has(e)) e.classList.remove('tut-hi'); });
			want.forEach((e) => e.classList.add('tut-hi'));
		};
		paint();
		const t = setInterval(paint, 300);
		return () => { clearInterval(t); document.querySelectorAll('.tut-hi').forEach((e) => e.classList.remove('tut-hi')); };
	});
</script>

{#if step}
	<div class={['coach', { small }]} role="region" aria-label="Tutorial" data-step={step.id}>
		<div class="head"><b>Tutorial</b> <span class="muted">{T.name} · step {T.step + 1} of {T.steps.length}</span><span class="sp"></span>
			<button class="tiny" onclick={() => (small = !small)} aria-expanded={!small}>{small ? 'Show' : 'Hide'}</button></div>
		{#if !small}
			<div class="say">{@html step.say}</div>
			{#if hint}<div class="hint" role="alert">{hint}</div>{:else if verdict?.nudge}<div class="nudge">{verdict.nudge}</div>{/if}
			{#if step.do === 'next' || step.do === 'finish'}<button class="primary" disabled={busy} onclick={go}>{step.do === 'finish' ? 'Done' : 'Next'}</button>{/if}
		{/if}
	</div>
{/if}

<style>
	.coach { position: absolute; top: 8px; left: 50%; transform: translateX(-50%); width: min(520px, calc(100% - 90px)); z-index: 20;
		background: var(--panel); border: 2px solid var(--accent); border-radius: 10px; padding: 8px 10px; box-shadow: 0 4px 16px #0008; font-size: 0.95em; }
	.coach.small { width: auto; }
	.head { display: flex; align-items: center; gap: 8px; }
	.sp { flex: 1; }
	.tiny { padding: 1px 8px; font-size: 0.85em; }
	.say { margin: 6px 0; line-height: 1.4; }
	.hint { color: var(--err); margin: 4px 0 6px; }
	.nudge { color: var(--accent); margin: 4px 0 6px; font-weight: 600; }
</style>
