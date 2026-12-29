<script lang="ts">
	// The star map, drawn as SVG with the art set's shapes. Stars, fleets and labels are placed in screen coordinates
	// so they keep a readable size at any zoom; only the background scales with the map.
	// Drag to pan, pinch or wheel to zoom, tap a fleet or star. Right-click (desktop) or long-press gives `onsend`.
	import type { Json } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { S, along, bring, cloudOutline, onMap, parsePoint, thisTurn, discOutline, fit, flipFrom, flipText, flipped, isHexCloud, type Disc, type Flip, hash01, toScreen, toWorld, zoomAt, type Cam, type Pt, type XY } from './geo.ts';
	import { pref } from '#lib/session.ts';
	import { untrack } from 'svelte';
	import { coord, plural, shipCount, stationed } from './text.ts';
	import { bestFirst, near, rangeOf, takeOut } from './buoys.ts';
	import type { Game } from './game.svelte.ts';
	import type { Snippet } from 'svelte';

	let { g, inset = 0, onsend, card }: {
		g: Game;
		/** Pixels at the bottom covered by the phone's sheet: fitting the map leaves them out. */
		inset?: number;
		/** Right-click or long-press on a star, or on empty space: a destination for the selected fleet. */
		onsend?: (dest: string | Pt, at: XY) => void;
		/** The open star's card, placed next to the star. */
		card?: Snippet;
	} = $props();

	let w = $state(0), h = $state(0);
	let cam = $state<Cam>({ x: 0, y: 0, k: 1 });
	/** Until the player pans or zooms, the map keeps fitting the space it has (the sheet and the window can change). */
	let moved = false;
	const A = $derived(app.art as Json);
	const esc = (t: string) => String(t).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);

	export function fitView(): void {
		if (!g.geo || !w || !h) return;
		moved = false;
		cam = fit(g.geo, w, Math.max(120, h - inset));
	}
	let flips = $state(false);
	const flipKey = $derived('mapFlip:' + g.id);
	$effect.pre(() => { g.flip = flipFrom(pref(flipKey)); });
	function flip(how: keyof Flip | null): void {
		g.flip = how ? flipped(g.flip, how) : flipFrom(null);
		pref(flipKey, flipText(g.flip) || null);
		fitView();
	}
	export function zoom(f: number): void {
		moved = true;
		cam = zoomAt(cam, w / 2, (h - inset) / 2, f);
	}
	$effect(() => {
		if (g.geo && w && h && inset >= 0 && !moved) fitView();
	});

	// ---- a point to look for: circles shrink onto it, as on an old sonar ----
	let finding = $state(false), typedPoint = $state(''), findErr = $state('');
	function find(e: SubmitEvent): void {
		e.preventDefault();
		const p = parsePoint(typedPoint), b = g.map!.bounds;
		findErr = !p ? 'Type two numbers, as in (\u22124.3, 7.5).' : !onMap(b, p) ? `That is off the map, which goes from ${coord(b.slice(0, 2))} to ${coord(b.slice(2))}.` : '';
		if (findErr) return;
		g.ping = p;
		finding = false;
	}
	$effect(() => {
		const p = g.ping;
		if (!p || !g.geo) return;
		untrack(() => {
			const to = bring(cam, g.geo!.px(p), w, h - inset);
			if (to === cam) return;
			moved = true;
			cam = to;
		});
	});

	const sc = (p: Pt): XY => toScreen(cam, g.geo!.px(p));
	const pingAt = $derived(g.ping && g.geo ? sc(g.ping) : null);
	/** Symbols grow a little when zoomed in and shrink a little when zoomed out. */
	const sz = $derived(Math.max(0.85, Math.min(1.6, cam.k * 1.6)));
	const showLabels = $derived(cam.k * S > 25);

	// the background (once per art set and map size), scaled with the map
	const PAD = 400;
	const bg = $derived(g.geo ? A.background(g.geo.w + 2 * PAD, g.geo.h + 2 * PAD) : '');
	const outlines = $derived((g.map?.clouds || []).flatMap((c: number[][]) => (isHexCloud(c) ? cloudOutline(c.map((d) => [d[0], d[1]] as Pt)) : discOutline(c as Disc[]))));
	const clouds = $derived(g.geo ? outlines.map((loop: Pt[]) => A.cloud(loop.map((p) => { const s = sc(p); return [s.x, s.y]; }))).join('') : '');

	const v = $derived(g.view);
	const entries = $derived(g.geo ? Object.entries(g.map.entries as Record<string, Pt>).map(([n, p]) => ({ n, s: sc(p) })) : []);
	const ranges = $derived.by(() => {
		if (!v || v.me.range == null || !g.geo) return '';
		const R = v.me.range * S * cam.k;
		const sources: Pt[] = [v.me.entry];
		for (const s of v.systems) if (s.planets.some((p: Json) => p.colony?.owner === v.me.id)) sources.push(g.star(s.name).pos);
		return sources.map((p) => { const c = sc(p); return A.range(c.x, c.y, R); }).join('');
	});
	const routes = $derived.by(() => {
		if (!v || !g.geo) return [];
		const o = g.orders, out: { line: string; stops: XY[] }[] = [];
		for (const f of g.mine) {
			if (f.id in o.moves && o.moves[f.id] === null) continue; // told to hold
			const pv = o.previews[f.id], route: Pt[] = pv ? pv.route : f.route || [], stops: Pt[] = pv ? pv.stops : f.stops || [];
			if (!route.length) continue;
			out.push({ line: A.route([f.pos || v.me.entry, ...route].map((p: Pt) => { const s = sc(p); return [s.x, s.y]; })), stops: stops.map(sc) });
		}
		return out;
	});
	const starList = $derived(g.geo ? (g.map.stars as Json[]).map((st) => ({
		st, s: sc(st.pos), explored: g.systems.has(st.name), dark: !!v?.dim_stars?.includes(st.name),
		// each star pulses on its own rhythm: 2.2 to 6 s from bright to bright; --per is one way, half of that
		ph: (hash01(st.name, 5) * -6).toFixed(2), per: (1.1 + hash01(st.name, 9) * 1.9).toFixed(2)
	})) : []);
	const colonies = $derived.by(() => {
		const out: { key: string; s: XY; color: string; due: boolean; old: boolean }[] = [];
		if (!v || !g.geo) return out;
		for (const sys of v.systems) {
			const st = g.star(sys.name);
			if (!st) continue;
			const s = sc(st.pos);
			let i = 0;
			for (const pl of sys.planets) if (pl.colony) {
				const due = pl.colony.owner === v.me.id && (v.colonies || []).some((c: Json) => c.star === sys.name && c.planet === pl.index && c.due_now);
				out.push({ key: sys.name + pl.index, s: { x: s.x - 9 * sz + i * 9 * sz, y: s.y - 13 * sz }, color: g.colorOf(pl.colony.owner), due, old: sys.seen != null });
				i++;
			}
		}
		return out;
	});
	/** Where forecasts see fleets of others going, and where they came from. */
	const bound = $derived.by(() => {
		if (!v || !g.geo) return [];
		return (v.fleets as Json[]).flatMap((f, i) => {
			const at = f.pos || (f.at && g.star(f.at)?.pos);
			return ([['to', f.bound_for], ['from', f.came_from]] as const).flatMap(([way, place]) => {
				const p = typeof place === 'string' ? g.star(place)?.pos : place;
				return p && at ? [{ key: way + i, way, a: sc(at), b: sc(p), color: g.colorOf(f.owner) }] : [];
			});
		});
	});
	const fleets = $derived.by(() => {
		const out: { f: Json; s: XY; color: string; dim: boolean }[] = [];
		if (!v || !g.geo) return out;
		const slots: Record<string, number> = {};
		for (const f of v.fleets) {
			const at: Pt = f.pos || (f.at && g.star(f.at)?.pos) || v.me.entry, key = f.at || at.join(',');
			const n = (slots[key] = (slots[key] || 0) + 1), s = sc(at);
			out.push({ f, s: { x: s.x + 16 * sz + (n - 1) * 25 * sz, y: s.y + 12 * sz }, color: f.unknown ? '#888' : g.colorOf(f.owner), dim: !f.pos && !f.at || f.cloak === 'on' || !!f.told });
		}
		return out;
	});
	/** Wormholes: their ends, and a thin line between two that belong together. Ruins and gates have a sign at their star. */
	const holes = $derived.by(() => {
		if (!v?.passages || !g.geo) return { ends: [], lines: [], signs: [] } as { ends: { key: string; s: XY; pos: Pt; star: string | null; open: boolean }[]; lines: { key: string; a: XY; b: XY }[]; signs: { key: string; s: XY; gate: boolean; dead: boolean }[] };
		const ends = new Map<string, { key: string; s: XY; pos: Pt; star: string | null; open: boolean }>(), lines: { key: string; a: XY; b: XY }[] = [];
		for (const w of v.passages.wormholes as Json[]) {
			for (const e of w.ends) if (e) ends.set(String(e.pos), { key: String(e.pos), s: sc(e.pos), pos: e.pos, star: e.star, open: ends.get(String(e.pos))?.open || !w.ends.every(Boolean) });
			if (w.ends[0] && w.ends[1]) lines.push({ key: w.id, a: sc(w.ends[0].pos), b: sc(w.ends[1].pos) });
		}
		const working = new Set((v.passages.gates as Json[]).map((x) => x.star));
		const signs = [...new Set([...Object.keys(v.passages.ruins), ...working])].map((n) => ({ key: n, s: sc(g.star(n).pos), gate: working.has(n), dead: !working.has(n) }));
		return { ends: [...ends.values()], lines, signs };
	});
	/** Gravity wells at colonies I know: enemies are stopped at this distance. */
	const WELL = 1.5;
	const wells = $derived(!v || !g.geo ? [] : (v.systems as Json[]).filter((s) => s.planets.some((p: Json) => p.colony?.gravity_well)).map((s) => ({ key: s.name as string, s: sc(g.star(s.name).pos), color: g.colorOf(s.planets.find((p: Json) => p.colony?.gravity_well).colony.owner) })));
	/** Sensor buoys of mine, and those my fleets are to leave behind: this turn, and on their lines. */
	const buoys = $derived.by(() => {
		if (!v?.buoys || !g.geo) return [];
		const out: { key: string; s: XY; left: number; range: number }[] = (v.buoys.out as Json[]).map((b, i) => ({ key: 'b' + i, s: sc(b.pos), left: b.left, range: b.range }));
		const o = g.orders;
		for (const f of g.mine) if (f.buoy_room) {
			const given = o.loads[f.id], have = { ...(given && 'aboard' in given ? given.aboard : f.aboard) }, line: Json | null = o.lines[f.id] ?? (f.id in o.moves || o.jumps[f.id] ? null : f.line);
			const held = f.id in o.moves && o.moves[f.id] === null, pv = o.previews[f.id], from: Pt = f.pos || v.me.entry;
			const way = held ? [from] : thisTurn(from, pv ? pv.route : f.route || [], pv ? pv.stops : f.stops || []);
			for (const [i, l] of (o.lays[f.id] ?? []).entries()) for (const k of takeOut(have, v.buoys.sizes, l.count, l.kind).slice(0, 1)) out.push({ key: `${f.id}:${i}`, s: sc(along(way, l.share)), left: 0, range: rangeOf(k) });
			const spots: Pt[] = (o.lines[f.id] ? pv?.spots : line?.spots) ?? [];
			for (const [i, k] of takeOut(have, v.buoys.sizes, spots.length, line?.kind ?? null).entries()) out.push({ key: `${f.id}~${i}`, s: sc(spots[i]), left: 0, range: rangeOf(k) });
		}
		return out;
	});
	const lineStart = $derived(g.lining?.start && g.geo ? sc(typeof g.lining.start === 'string' ? g.star(g.lining.start).pos : g.lining.start) : null);
	/** A click while a line of buoys is pointed out. */
	function point(t: Element | null, at: XY): void {
		const l = g.lining!, f = v?.fleets.find((x: Json) => x.id && x.id === t?.getAttribute('data-fleet'));
		const p = t?.getAttribute('data-star') ?? f?.at ?? near(g.geo!.units(toWorld(cam, at.x, at.y)) as Pt);
		if (typeof p !== 'string' && !onMap(g.map!.bounds, p)) return g.say('That is off the map.', true);
		if (!l.start) { g.lining = { ...l, start: p }; return; }
		if (String(p) === String(l.start)) return g.say('The line has to end somewhere else.', true);
		g.lining = null;
		const mine = g.mine.find((x: Json) => x.id === l.fid), given = g.orders.loads[l.fid], have = (given && 'aboard' in given ? given.aboard : mine?.aboard) ?? {};
		const best = bestFirst(have, v!.buoys.sizes)[0];
		void g.orders.setLine(l.fid, { start: l.start, to: p, every: best ? 2 * rangeOf(best) : 2, kind: null }).then((why) => why && g.say(why, true));
	}
	const cardAt = $derived.by(() => {
		if (g.spotSel && g.geo) return sc(g.spotSel);
		if (!g.starSel || !g.geo) return null;
		const st = g.star(g.starSel);
		return st ? sc(st.pos) : null;
	});
	let cardW = $state(280), cardH = $state(200);
	const cardPos = $derived.by(() => {
		if (!cardAt) return null;
		let x = cardAt.x + 18, y = cardAt.y - 14;
		if (x + cardW > w - 6) x = cardAt.x - 18 - cardW; // flip to the left near the right edge
		x = Math.max(4, Math.min(x, w - cardW - 4));
		y = Math.max(4, Math.min(y, h - inset - cardH - 4));
		return { x, y };
	});

	// ---- pointer handling: pan, pinch, tap, long-press ----
	let svgEl: SVGSVGElement = $state()!;
	const pointers = new Map<number, XY>();
	let drag: { x: number; y: number; moved: boolean; target: Element | null; t: number } | null = null;
	let pinch: number | null = null;
	let press: ReturnType<typeof setTimeout> | null = null;
	const local = (e: PointerEvent | MouseEvent): XY => {
		const r = svgEl.getBoundingClientRect();
		return { x: e.clientX - r.left, y: e.clientY - r.top };
	};
	const hit = (el: EventTarget | null) => (el instanceof Element ? el.closest('[data-star],[data-fleet],[data-hole]') : null);

	function down(e: PointerEvent) {
		if (e.button !== 0 && e.pointerType === 'mouse') return;
		svgEl.setPointerCapture(e.pointerId);
		flips = finding = false;
		const p = local(e);
		pointers.set(e.pointerId, p);
		if (pointers.size === 1) {
			drag = { ...p, moved: false, target: hit(e.target), t: Date.now() };
			if (press) clearTimeout(press);
			if (e.pointerType !== 'mouse') press = setTimeout(() => { if (drag && !drag.moved) { send(drag.target, drag); drag = null; } }, 550);
		} else pinch = null;
	}
	function move(e: PointerEvent) {
		const prev = pointers.get(e.pointerId);
		if (!prev) return;
		const p = local(e);
		pointers.set(e.pointerId, p);
		if (pointers.size === 2) {
			const [a, b] = [...pointers.values()], d = Math.hypot(a.x - b.x, a.y - b.y);
			if (pinch) {
				moved = true;
				cam = zoomAt(cam, (a.x + b.x) / 2, (a.y + b.y) / 2, d / pinch);
			}
			pinch = d;
			if (drag) drag.moved = true;
			return;
		}
		if (drag && Math.abs(p.x - drag.x) + Math.abs(p.y - drag.y) > 6) drag.moved = true;
		if (drag?.moved) {
			moved = true;
			cam = { ...cam, x: cam.x - (p.x - prev.x) / cam.k, y: cam.y - (p.y - prev.y) / cam.k };
		}
	}
	function up(e: PointerEvent) {
		pointers.delete(e.pointerId);
		pinch = null;
		if (press) clearTimeout(press);
		if (drag && !drag.moved && pointers.size === 0) { if (g.lining) point(drag.target, local(e)); else tap(drag.target); }
		if (pointers.size === 0) drag = null;
	}
	function tap(t: Element | null) {
		const fid = t?.getAttribute('data-fleet'), star = t?.getAttribute('data-star');
		if (fid) {
			const f = g.view?.fleets.find((x: Json) => x.id === fid);
			if (f?.mine && !stationed(f)) g.selectFleet(g.selected === fid ? null : fid);
			else if (f?.at) g.openStar(f.at);
		} else if (star) g.openStar(g.starSel === star ? null : star);
		else if (t?.hasAttribute('data-hole')) {
			const e = holes.ends.find((x) => x.key === t.getAttribute('data-hole'));
			if (e) g.openSpot(String(g.spotSel) === e.key ? null : e.pos as [number, number]);
		}
		else {
			g.openStar(null);
			g.selectFleet(null);
		}
	}
	function send(t: Element | null, at: XY) {
		const star = t?.getAttribute('data-star');
		if (star) onsend?.(star, at);
		else if (!t && g.geo) onsend?.(g.geo.units(toWorld(cam, at.x, at.y)).map((x) => Math.round(x * 100) / 100) as Pt, at);
	}
	function wheel(e: WheelEvent) {
		e.preventDefault();
		const p = local(e);
		moved = true;
		cam = zoomAt(cam, p.x, p.y, e.deltaY < 0 ? 1.15 : 1 / 1.15);
	}
	function context(e: MouseEvent) {
		e.preventDefault();
		send(hit(e.target), local(e));
	}
</script>

<div class="map" bind:clientWidth={w} bind:clientHeight={h} style="background:{A.ui.bg}">
	{#if g.geo}
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<svg bind:this={svgEl} width={w} height={h} font-family={A.font.replace(/"/g, "'")} role="application" aria-label="Star map"
			onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} onwheel={wheel} oncontextmenu={context}>
			<g transform="translate({(-PAD - cam.x) * cam.k} {(-PAD - cam.y) * cam.k}) scale({cam.k})">{@html bg}</g>
			<g class="clouds">{@html clouds}</g>
			{#each entries as en (en.n)}
				<g class="entry">{@html A.entry(en.s.x, en.s.y) + A.label(en.s.x + 11, en.s.y - 9, 'E' + en.n)}</g>
			{/each}
			<g class="range">{@html ranges}</g>
			{#each routes as r, i (i)}
				<g class="route">{@html r.line}
					{#each r.stops as p, j (j)}<circle cx={p.x} cy={p.y} r="3.5" fill={j === 0 ? A.ui.accent : 'none'} stroke={A.ui.accent} stroke-width="1.5" />{/each}
				</g>
			{/each}
			{#each wells as x (x.key)}<circle class="tunnel" data-well={x.key} cx={x.s.x} cy={x.s.y} r={WELL * S * cam.k} fill={x.color} fill-opacity=".08" stroke={x.color} stroke-opacity=".6" stroke-width="1.2" />{/each}
			{#each buoys as b (b.key)}
				<g data-buoy={b.left || 'planned'} transform="translate({b.s.x} {b.s.y})" stroke={g.colorOf(v.me.id)}>
					<circle class="tunnel" r={b.range * S * cam.k} fill={g.colorOf(v.me.id)} fill-opacity=".07" stroke-opacity=".35" stroke-width="1" stroke-dasharray={b.left ? undefined : '4 4'} />
					<g transform="scale({sz})"><path d="M0 -5.5L4.5 0L0 5.5L-4.5 0Z" fill={A.ui.bg} stroke-width="1.5" /><circle r="1.5" fill={g.colorOf(v.me.id)} stroke="none" /></g>
					<title>{b.left ? `Your sensor buoy: works for ${plural(b.left, 'more turn')}` : 'A sensor buoy is to be left here'}</title>
				</g>
			{/each}
			{#each holes.lines as l (l.key)}<line class="tunnel" x1={l.a.x} y1={l.a.y} x2={l.b.x} y2={l.b.y} stroke="#b98cff" stroke-opacity=".75" stroke-width="1.6" stroke-dasharray="3 6" />{/each}
			{#each holes.ends as e (e.key)}
				<g class={['hole', { at: e.star }]} data-hole={e.star ? undefined : e.key} data-mouth={e.key} transform="translate({e.star ? e.s.x - 15 * sz : e.s.x} {e.star ? e.s.y + 11 * sz : e.s.y}) scale({sz * (e.star ? 0.75 : 1)})">
					<circle r="14" fill="transparent" />
					<ellipse rx="9" ry="5.5" fill={A.ui.bg} fill-opacity=".6" stroke="#b98cff" stroke-width="1.8" />
					<path d="M-6 0c0-3.5 9.5-4 9.5 0c0 2.6-6 2.4-6 0" fill="none" stroke="#b98cff" stroke-width="1.4" />
					{#if e.open}<text x="10" y="-4" fill="#b98cff" font-size="11" font-weight="700">?</text>{/if}
				</g>
			{/each}
			{#each holes.signs as r (r.key)}
				<g class="sign" data-sign={r.key} transform="translate({r.s.x + 15 * sz} {r.s.y - 11 * sz}) scale({sz})" opacity={r.dead ? 0.6 : 1}>
					{#if r.gate}<circle r="5" fill="none" stroke="#6fd6ff" stroke-width="2" /><circle r="1.6" fill="#6fd6ff" />
					{:else}<path d="M-5 5V-2M0 5V-5M5 5V0M-7 5H7" fill="none" stroke="#d8c49a" stroke-width="1.7" />{/if}
				</g>
			{/each}
			{#each starList as x (x.st.name)}
				<g class={["star", { dark: x.dark }]} data-star={x.st.name} transform="translate({x.s.x} {x.s.y})">
					<circle r={16 * sz} fill="transparent" />
					<g class="pulse" style="--ph:{x.ph}s;--per:{x.per}s" transform="scale({sz})">
						<circle class="glow" r="6" fill={A.starColors[x.st.color]} />
						<g class="glyph">{@html A.star(x.st.color, 6)}</g>
					</g>
					{#if x.dark}<circle class="swarm" data-swarm r={8.5 * sz} fill="none" stroke={A.starColors[x.st.color]} stroke-width={2.5 * sz} stroke-dasharray="{2 * sz} {1.6 * sz}" />{/if}
					{#if x.explored}<circle r={11 * sz} fill="none" stroke={A.ui.text} stroke-opacity=".45" stroke-width="1" />{/if}
					{#if g.starSel === x.st.name}<circle r={15 * sz} fill="none" stroke={A.ui.accent} stroke-width="2" />{/if}
				</g>
				{#if showLabels}<g class="label">{@html A.label(x.s.x + 10 * sz, x.s.y + 4 + 12 * sz, esc(x.st.name))}</g>{/if}
			{/each}
			{#each bound as l (l.key)}<line class="tunnel" data-bound={l.way} x1={l.a.x} y1={l.a.y} x2={l.b.x} y2={l.b.y} stroke={l.color} stroke-width={l.way === 'to' ? 1.6 : 1.2} stroke-dasharray={l.way === 'to' ? '7 4' : '1.5 5'} />{/each}
			{#each colonies as c (c.key)}
				<g class={["colony", { old: c.old }]} transform="translate({c.s.x} {c.s.y}) scale({sz})">{@html A.colony(c.color)}
					{#if c.due}<circle r="7" fill="none" stroke={A.ui.accent} stroke-width="1.5" />{/if}
				</g>
			{/each}
			{#each fleets as x, i (x.f.id ?? i)}
				<g class={["fleet", { dim: x.dim }]} data-fleet={x.f.id} data-post-mark={stationed(x.f) ? '' : undefined} transform="translate({x.s.x} {x.s.y}) scale({sz * 1.2})">
					<rect x="-12" y="-11" width="24" height="22" fill="transparent" />
					{@html (stationed(x.f) ? A.post : A.fleet)(x.color, x.f.dim ? '?' : String(shipCount(x.f.ships)))}
					{#if x.f.mine && g.selected === x.f.id}<rect x="-13" y="-11" width="26" height="22" rx="4" fill="none" stroke={A.ui.accent} stroke-width="2" />{/if}
				</g>
			{/each}
			{#if lineStart}<circle class="tunnel" data-line-start cx={lineStart.x} cy={lineStart.y} r="13" fill="none" stroke={A.ui.accent} stroke-width="2.5" stroke-dasharray="4 3" />{/if}
			{#if pingAt}
				<g class="sonar" data-ping transform="translate({pingAt.x} {pingAt.y})" stroke={A.ui.accent} fill="none">
					{#each [0, 1, 2] as i (i)}<circle class="ring" r="70" stroke-width="2.5" style="--i:{i}" />{/each}
					<path d="M-9 0H-3M3 0H9M0 -9V-3M0 3V9" stroke-width="2" />
				</g>
				<g class="label">{@html A.label(pingAt.x + 12, pingAt.y - 14, coord(g.ping!))}</g>
			{/if}
		</svg>
		{#if g.lining}<div class="lining" role="status">{g.lining.start ? 'Now click where the line ends.' : 'Click where the line of buoys starts: a star or any point.'} <button onclick={() => (g.lining = null)}>Cancel</button></div>{/if}
		<div class="zoom">
			<button aria-label="Zoom in" onclick={() => zoom(1.3)}>+</button>
			<button aria-label="Zoom out" onclick={() => zoom(1 / 1.3)}>−</button>
			<button aria-label="Show the whole map" onclick={fitView}>⤢</button>
			<button class={{ on: flipText(g.flip) }} aria-label="Flip the map" title="Flip the map{flipText(g.flip) ? ' (it is flipped now)' : ''}" aria-expanded={flips} onclick={() => { flips = !flips; finding = false; }}>⇄</button>
			<button class={{ on: g.ping }} aria-label="Find a point" title="Find a point by its coordinates" aria-expanded={finding} onclick={() => { finding = !finding; flips = false; findErr = ''; }}>⌖</button>
			{#if finding}
				<form class="find" onsubmit={find}>
					<label>Coordinates <!-- svelte-ignore a11y_autofocus --><input bind:value={typedPoint} placeholder={'\u22124.3, 7.5'} autocomplete="off" autofocus /></label>
					<div><button>Show</button> {#if g.ping}<button type="button" onclick={() => { g.ping = null; finding = false; }}>Clear</button>{/if}</div>
					{#if findErr}<div class="err" role="alert">{findErr}</div>{/if}
				</form>
			{/if}
			{#if flips}
				<div class="flips" role="group" aria-label="Flip the map">
					<button onclick={() => flip('h')}>↔ Left–right</button>
					<button onclick={() => flip('v')}>↕ Top–bottom</button>
					<button onclick={() => flip('d')}>⤡ Diagonal</button>
					<button disabled={!flipText(g.flip)} onclick={() => flip(null)}>As it was</button>
				</div>
			{/if}
		</div>
		{#if cardPos && card}
			<div class="card" style="left:{cardPos.x}px;top:{cardPos.y}px" bind:clientWidth={cardW} bind:clientHeight={cardH}>{@render card()}</div>
		{/if}
	{/if}
</div>

<style>
	.map { position: relative; width: 100%; height: 100%; overflow: hidden; touch-action: none; user-select: none; }
	svg { display: block; cursor: grab; }
	.star, .fleet, [data-hole] { cursor: pointer; }
	.colony.old { opacity: 0.45; }
	.fleet.dim { opacity: 0.55; }
	.star.dark .pulse { opacity: 0.35; }
	.hole.at, .sign, .tunnel, .label, .clouds, .range, .route, .entry { pointer-events: none; }
	/* The star swells and brightens, and a glow grows out of it. Sizes are transforms, so they follow the zoom. */
	.glyph { animation: pulse var(--per) ease-in-out var(--ph) infinite alternate; }
	.glow { opacity: 0; animation: glow var(--per) ease-in-out var(--ph) infinite alternate; }
	@keyframes pulse { from { opacity: 0.72; transform: scale(0.9); } to { opacity: 1; transform: scale(1.1); } }
	@keyframes glow { from { opacity: 0; transform: scale(1.5); } to { opacity: 0.22; transform: scale(2.4); } }
	@media (prefers-reduced-motion: reduce) { .glyph, .glow { animation: none; } .ring { animation: none; opacity: 0.9; transform: scale(calc((var(--i) + 1) / 3)); } }
	.lining { position: absolute; left: 50%; top: 8px; transform: translateX(-50%); z-index: 6; max-width: calc(100% - 110px); background: var(--panel); border: 1px solid var(--accent); border-radius: 10px; padding: 6px 10px; box-shadow: 0 4px 18px #0008; }
	.zoom { position: absolute; left: 8px; top: 8px; display: flex; flex-direction: column; gap: 4px; }
	.zoom button { width: 34px; height: 34px; padding: 0; font-size: 18px; line-height: 1; opacity: 0.85; }
	.zoom > .on { border-color: var(--accent); color: var(--accent); opacity: 1; }
	.zoom .find { position: absolute; left: 40px; top: 152px; width: 190px; display: flex; flex-direction: column; gap: 6px; padding: 8px; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; z-index: 6; }
	.zoom .find input { width: 100%; box-sizing: border-box; }
	.zoom .find button { width: auto; height: 32px; padding: 0 10px; font-size: 1em; opacity: 1; }
	.sonar { pointer-events: none; }
	.ring { opacity: 0; animation: sonar 2.4s linear calc(var(--i) * -0.8s) infinite; }
	@keyframes sonar { from { opacity: 0; transform: scale(1); } 25% { opacity: 0.9; } to { opacity: 1; transform: scale(0.08); } }
	.zoom .flips { position: absolute; left: 40px; top: 0; display: flex; flex-direction: column; gap: 4px; padding: 6px; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; z-index: 6; }
	.zoom .flips button { width: auto; height: 34px; padding: 0 10px; font-size: 1em; text-align: left; white-space: nowrap; opacity: 1; }
	.zoom .flips button:disabled { opacity: 0.45; }
	.card { position: absolute; width: min(300px, calc(100% - 8px)); max-height: calc(100% - 8px); overflow: auto; z-index: 5;
		background: var(--panel); border: 1px solid var(--border); border-radius: 8px; box-shadow: 0 6px 24px #0008; touch-action: auto; user-select: text; }
</style>
