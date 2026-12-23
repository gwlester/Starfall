<script lang="ts">
	// Draws a star map (format 2) and, unless read-only, lets its creator paint and erase clouds and mark the entry
	// points, home stars and the guarded star (R42-6: the editor does not move or add stars). Wheel or buttons zoom;
	// drag with "Look" to pan. World units, north up.
	import { cloudOutline, discOutline, type Disc, type Pt } from '#lib/game/geo.ts';
	import type { Json } from '#lib/api.ts';

	const TYPE_COLOR: Record<string, string> = { B: '#58a6ff', F: '#3fb950', G: '#e3b341', K: '#f0883e', M: '#f85149' };
	// plain: only stars, clouds and entry points (a game's map), so the key leaves the rest out
	let { map = $bindable(), readonly = false, plain = false }: { map: Json; readonly?: boolean; plain?: boolean } = $props();

	type Tool = 'look' | 'cloud' | 'erase' | 'entry' | 'home' | 'guard';
	let tool = $state<Tool>('look'), brush = $state(1.0), homeFor = $state(1);
	let svg = $state<SVGSVGElement | null>(null);

	const box = $derived.by(() => {
		const xs = [...map.stars.map((s: Json) => s.x), ...map.entries.map((e: Json) => e.x)];
		const ys = [...map.stars.map((s: Json) => s.y), ...map.entries.map((e: Json) => e.y)];
		const pad = 2.5;
		return { x0: Math.min(...xs) - pad, x1: Math.max(...xs) + pad, y0: Math.min(...ys) - pad, y1: Math.max(...ys) + pad };
	});
	let view = $state<{ x: number; y: number; w: number; h: number } | null>(null);
	const vb = $derived(view || { x: box.x0, y: -box.y1, w: box.x1 - box.x0, h: box.y1 - box.y0 });
	const unit = $derived(vb.w / 900); // about one screen pixel, for line widths

	const outlines = $derived.by(() => {
		const hex = map.clouds.filter((c: Json) => c.sides === 6), round = map.clouds.filter((c: Json) => c.sides !== 6);
		const loops = [...(hex.length ? cloudOutline(hex.map((c: Json) => [c.x, c.y] as Pt)) : []), ...discOutline(round.map((c: Json) => [c.x, c.y, c.r] as Disc))];
		return loops.map((loop: Pt[]) => 'M' + loop.map((p) => `${p[0].toFixed(3)},${(-p[1]).toFixed(3)}`).join('L') + 'Z').join('');
	});
	const homeOf = $derived(Object.fromEntries((map.home_stars || []).map((h: string, i: number) => [h, i + 1])));

	function world(ev: PointerEvent | WheelEvent): Pt {
		const pt = svg!.createSVGPoint();
		pt.x = ev.clientX;
		pt.y = ev.clientY;
		const q = pt.matrixTransform(svg!.getScreenCTM()!.inverse());
		return [q.x, -q.y];
	}
	const near = (p: Pt, x: number, y: number) => Math.hypot(p[0] - x, p[1] - y);
	const starAt = (p: Pt) => {
		let best: Json = null, bd = 0.8;
		for (const s of map.stars) { const d = near(p, s.x, s.y); if (d < bd) { bd = d; best = s; } }
		return best;
	};

	let drag: { p: Pt; v: typeof vb } | null = null, painting = false, last: Pt | null = null;
	function addDisc(p: Pt) {
		if (map.stars.some((s: Json) => near(p, s.x, s.y) < brush + 0.1) || map.entries.some((e: Json) => near(p, e.x, e.y) < brush + 0.1)) return;
		if (last && near(p, last[0], last[1]) < brush * 0.6) return;
		map.clouds = [...map.clouds, { x: +p[0].toFixed(3), y: +p[1].toFixed(3), r: +brush.toFixed(2) }];
		last = p;
	}
	function eraseAt(p: Pt) {
		const keep = map.clouds.filter((c: Json) => near(p, c.x, c.y) > c.r);
		if (keep.length !== map.clouds.length) map.clouds = keep;
	}
	function down(ev: PointerEvent) {
		const p = world(ev);
		if (readonly || tool === 'look') {
			drag = { p: [ev.clientX, ev.clientY], v: { ...vb } };
			(ev.target as Element).setPointerCapture?.(ev.pointerId);
			return;
		}
		if (tool === 'cloud') { painting = true; last = null; addDisc(p); }
		else if (tool === 'erase') { painting = true; eraseAt(p); }
		else if (tool === 'entry') {
			const i = map.entries.findIndex((e: Json) => near(p, e.x, e.y) < 0.8);
			if (i >= 0) {
				map.entries = map.entries.filter((_: Json, k: number) => k !== i);
				map.home_stars = (map.home_stars || []).filter((_: string, k: number) => k !== i);
			} else map.entries = [...map.entries, { x: +p[0].toFixed(3), y: +p[1].toFixed(3) }];
			map.max_players = map.entries.length;
		} else if (tool === 'home') {
			const s = starAt(p);
			if (!s || homeFor < 1 || homeFor > map.entries.length) return;
			const hs = [...(map.home_stars || [])];
			while (hs.length < map.entries.length) hs.push('');
			for (let k = 0; k < hs.length; k++) if (hs[k] === s.name) hs[k] = '';
			hs[homeFor - 1] = s.name;
			if (s.type !== 'G') map.stars = map.stars.map((x: Json) => (x.name === s.name ? { ...x, type: 'G' } : x));
			map.home_stars = hs;
			if (homeFor < map.entries.length) homeFor += 1;
		} else if (tool === 'guard') {
			const s = starAt(p);
			if (s) map.guarded = map.guarded === s.name ? null : s.name;
		}
	}
	function move(ev: PointerEvent) {
		if (drag && svg) {
			const k = vb.w / svg.clientWidth;
			view = { ...drag.v, x: drag.v.x - (ev.clientX - drag.p[0]) * k, y: drag.v.y - (ev.clientY - drag.p[1]) * k };
		} else if (painting) {
			const p = world(ev);
			if (tool === 'cloud') addDisc(p);
			else eraseAt(p);
		}
	}
	function up() { drag = null; painting = false; last = null; }
	function zoom(f: number, at?: Pt) {
		const c = at ? [at[0], -at[1]] : [vb.x + vb.w / 2, vb.y + vb.h / 2];
		view = { x: c[0] - (c[0] - vb.x) * f, y: c[1] - (c[1] - vb.y) * f, w: vb.w * f, h: vb.h * f };
	}
	function wheel(ev: WheelEvent) {
		ev.preventDefault();
		zoom(ev.deltaY > 0 ? 1.2 : 1 / 1.2, world(ev));
	}
</script>

{#if !readonly}
	<div class="tools" role="toolbar" aria-label="Map tools">
		{#each [['look', 'Look (drag to move)'], ['cloud', 'Paint cloud'], ['erase', 'Erase cloud'], ['entry', 'Entry points'], ['home', 'Home stars'], ['guard', 'Guarded star']] as [id, label] (id)}
			<label class="tool"><input type="radio" name="tool" value={id} bind:group={tool} /> {label}</label>
		{/each}
	</div>
	<p class="muted hint" data-testid="tool-hint">
		{#if tool === 'look'}Drag to move around; use the wheel or + and − to zoom.
		{:else if tool === 'cloud'}Press and drag to paint. Brush <input aria-label="brush size" type="range" min="0.4" max="3" step="0.1" bind:value={brush} /> {brush.toFixed(1)} units. Clouds never cover a star or an entry point.
		{:else if tool === 'erase'}Press and drag over cloud to remove it.
		{:else if tool === 'entry'}Click near the edge to add an entry point (players enter there); click one to remove it. The map takes one player per entry point ({map.entries.length} now).
		{:else if tool === 'home'}Home star for entry <select aria-label="entry for the home star" bind:value={homeFor}>{#each map.entries as _e, i (i)}<option value={i + 1}>{i + 1}</option>{/each}</select>: click a star (it becomes type G). Used by the quick-start scenario.
		{:else}Click a star to guard it with 5 neutral dreadnoughts (optional rule H2); click it again to clear.{/if}
	</p>
{/if}
<div class="wrap">
	<svg bind:this={svg} viewBox="{vb.x} {vb.y} {vb.w} {vb.h}" role="application" aria-label="Star map{readonly ? '' : ' editor'}" data-testid="map-editor"
		class={['map', tool !== 'look' && !readonly && 'paint']} onpointerdown={down} onpointermove={move} onpointerup={up} onpointerleave={up} onwheel={wheel}>
		<rect x={vb.x - vb.w} y={vb.y - vb.h} width={vb.w * 3} height={vb.h * 3} fill="#0b0f17" />
		<path d={outlines} fill="#8fa3c0" fill-opacity=".18" stroke="#8fa3c0" stroke-opacity=".5" stroke-width={unit} data-testid="clouds" />
		{#each map.entries as e, i (i)}
			<g transform="translate({e.x} {-e.y})" data-entry={i + 1}>
				<rect x="-0.45" y="-0.45" width="0.9" height="0.9" fill="none" stroke="#fff" stroke-width={unit * 1.5} transform="rotate(45)" />
				<text y="0.25" text-anchor="middle" font-size="0.7" fill="#fff">{i + 1}</text>
			</g>
		{/each}
		{#each map.stars as s (s.name)}
			<g transform="translate({s.x} {-s.y})" data-star={s.name}>
				{#if homeOf[s.name]}<circle r="0.55" fill="none" stroke="#fff" stroke-width={unit * 1.5} /><text x="0.65" y="-0.45" font-size="0.5" fill="#fff">home {homeOf[s.name]}</text>{/if}
				{#if map.guarded === s.name}<rect x="-0.6" y="-0.6" width="1.2" height="1.2" fill="none" stroke="#ff7ab6" stroke-width={unit * 2} /><text x="0.7" y="0.6" font-size="0.5" fill="#ff7ab6">guarded</text>{/if}
				<circle r="0.22" fill={TYPE_COLOR[s.type] || '#ccc'} />
				{#if vb.w < 60}<text y="0.75" text-anchor="middle" font-size="0.42" fill="#c9d1d9">{s.name}</text>{/if}
			</g>
		{/each}
	</svg>
	<div class="zoom"><button aria-label="Zoom in" onclick={() => zoom(1 / 1.4)}>+</button><button aria-label="Zoom out" onclick={() => zoom(1.4)}>−</button><button onclick={() => (view = null)}>Fit</button></div>
</div>
<p class="muted legend">
	{#each Object.entries(TYPE_COLOR) as [t, c] (t)}<span><svg width="10" height="10" aria-hidden="true"><circle cx="5" cy="5" r="4" fill={c} /></svg> {t}</span>{/each}
	· ◇ entry point{plain ? '' : ' · ○ home star · □ guarded star'}
</p>

<style>
	.tools { display: flex; flex-wrap: wrap; gap: 4px 12px; }
	.tool { display: inline-flex; gap: 4px; align-items: center; }
	.hint { min-height: 1.4em; margin: 4px 0; }
	.wrap { position: relative; }
	.map { width: 100%; height: min(70vh, 640px); display: block; border: 1px solid var(--border); border-radius: 6px; touch-action: none; cursor: grab; }
	.map.paint { cursor: crosshair; }
	.zoom { position: absolute; right: 8px; top: 8px; display: flex; gap: 4px; }
	.legend span { margin-right: 8px; }
</style>
