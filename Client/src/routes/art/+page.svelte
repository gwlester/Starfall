<script lang="ts">
	// @ts-nocheck -- the art set samples (R41), the same drawings the game uses.
	import { page } from '$app/state';
	import { ART_SETS, SHIP_TYPES, PLANETS } from '#lib/art/sets.js';
	const BASE_PLAYER = { beavers: "#a0693a", bwbach: "#c4ccd8", alp: "#3ddc84", badgers: "#ff5252", human: "#c792ea" };
	const NAMES = { beavers: "Beavers", bwbach: "Bwbach", alp: "Alp", badgers: "Badgers", human: "Human" };
	const SHIP_NAME = { scout: "scout", corvette: "corvette", cruiser: "cruiser", dreadnought: "dreadnought", transport: "transport", patrol_boat: "patrol boat", gunboat: "gunboat", monitor: "monitor" };
	const PLANET_NAME = { terran: "terran", sub_terran: "sub-terran", minimal_terran: "minimal-terran", barren: "barren" };
	// A small made-up corner of a map (not the game's star chart).
	const STARS = [["Vela", 120, 90, "yellow"], ["Tessar", 250, 60, "blue"], ["Orrin", 330, 170, "orange"], ["Kesh", 190, 230, "red"],
	  ["Myra", 470, 110, "green"], ["Sabik", 520, 260, "yellow"], ["Lun", 80, 300, "orange"], ["Dax", 400, 300, "blue"]];
	const CLOUD = [[260, 250], [320, 225], [360, 255], [345, 300], [290, 320], [250, 290]];

	function mapSvg(A) {
	  const W = 640, H = 360, PLAYER = A.players || BASE_PLAYER;
	  let b = A.background(W, H) + A.cloud(CLOUD) + A.range(120, 90, 170) + A.route([[120, 90], [190, 150], [330, 170]]);
	  for (const [n, x, y, c] of STARS) b += `<g transform="translate(${x} ${y})">${A.star(c, 6)}</g>` + A.label(x + 12, y + 16, n);
	  b += `<g transform="translate(128 98)">${A.colony(PLAYER.alp)}</g><g transform="translate(478 118)">${A.colony(PLAYER.badgers)}</g>`;
	  b += `<g transform="translate(150 62)">${A.fleet(PLAYER.alp, "12")}</g><g transform="translate(205 160)">${A.fleet(PLAYER.alp, "4")}</g>`;
	  b += `<g transform="translate(492 82)">${A.fleet(PLAYER.badgers, "6")}</g>` + A.entry(600, 330);
	  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="${A.font.replace(/"/g, "'")}">${b}</svg>`;
	}

	function section(A) {
	  const u = A.ui, PLAYER = A.players || BASE_PLAYER;
	  const tiles = (items) => `<div class="row">${items.map(([pic, name]) => `<div class="tile" style="color:${u.muted}">${pic}<span>${name}</span></div>`).join("")}</div>`;
	  return `<div class="set" style="background:${u.bg};color:${u.text};font-family:${A.font}">
	    <h2 style="color:${u.accent}">${A.name}</h2>
	    <div class="grid">
	      <div class="map">${mapSvg(A)}</div>
	      <div>
	        <h3 style="color:${u.muted}">Race emblems</h3>
	        ${tiles(Object.keys(NAMES).map(r => [A.emblem(r, PLAYER[r], 40), NAMES[r]]))}
	        <h3 style="color:${u.muted}">Ships</h3>
	        ${tiles(SHIP_TYPES.map(t => [A.ship(t, PLAYER.alp, 36), SHIP_NAME[t]]))}
	        <h3 style="color:${u.muted}">Planets</h3>
	        ${tiles(PLANETS.map(p => [A.planet(p, 36), PLANET_NAME[p]]))}
	        <h3 style="color:${u.muted}">Panel</h3>
	        <div class="card" style="background:${u.panel};border-color:${u.border}">
	          <b>Fleet 'Vanguard' at 'Vela'</b><br><span style="color:${u.muted}">4 cruisers, 2 transports · speed 3</span><br>
	          <span style="color:${u.ok}">Planned: move to 'Orrin' (arrives turn 12)</span><br>
	          <span style="color:${u.err}">Enemy warships seen at 'Myra'</span><br>
	          <span class="btn" style="background:${u.button};color:${u.buttonText}">Send here</span><span class="btn" style="border:1px solid ${u.border};color:${u.text}">Split fleet</span>
	        </div>
	      </div>
	    </div></div>`;
	}
	const only = $derived(page.url.searchParams.get('set'));
	const html = $derived(ART_SETS.filter((a) => !only || a.id === only).map(section).join(''));
</script>

<svelte:head><title>Starfall art sets</title></svelte:head>
<div class="samples">{@html html}</div>

<style>
	.samples { background: #222; }
	.samples :global(.set) { padding: 18px 22px 24px; }
	.samples :global(.set h2) { margin: 0 0 4px; font-weight: 600; }
	.samples :global(.grid) { display: grid; grid-template-columns: 640px 1fr; gap: 18px; align-items: start; }
	.samples :global(.map) { border-radius: 6px; overflow: hidden; line-height: 0; }
	.samples :global(.row) { display: flex; flex-wrap: wrap; gap: 10px; margin: 6px 0 12px; }
	.samples :global(.tile) { display: flex; flex-direction: column; align-items: center; font-size: 11px; width: 62px; gap: 2px; text-align: center; }
	.samples :global(h3) { font-size: 12px; text-transform: uppercase; letter-spacing: .08em; margin: 10px 0 2px; font-weight: 600; }
	.samples :global(.card) { border: 1px solid; border-radius: 6px; padding: 10px 12px; font-size: 13px; line-height: 1.45; max-width: 420px; }
	.samples :global(.btn) { display: inline-block; padding: 4px 10px; border-radius: 4px; margin: 6px 6px 0 0; font-size: 12px; }
</style>
