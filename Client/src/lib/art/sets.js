// @ts-nocheck -- the art sets (R40-6, R41), drawn in code; moved here from Client/art/sets.js (the samples are the /art page).
// Sun Barons art sets, drawn in code (R38-2, R40-6, R41). Each set is the whole look: map background, stars, clouds,
// ships, race emblems, planet and colony markers, panel colors and fonts. Words are the same in every set.
// Every picture is an SVG string, so nothing needs licensing. This file is the sample; the Svelte client will use the
// same functions (ported to TypeScript), one folder per set.
//
// A set: { id, name, font, players (optional: player colors for this set), ui: {bg, panel, border, text, muted, accent, ok, err, button, buttonText},
//          starColors, background(w, h), cloud(points), star(color, r), ship(type, color, size),
//          emblem(race, color, size), planet(type, size), colony(color), fleet(color, label), post(color, label): a shield, for ships that cannot leave their star, route(points), range(cx, cy, r),
//          entry(x, y) }

export const SHIP_TYPES = ["scout", "corvette", "cruiser", "dreadnought", "transport", "patrol_boat", "gunboat", "monitor", "carrier", "habitat_ship"];
export const RACES = ["beavers", "bwbach", "alp", "badgers", "human"];
export const PLANETS = ["terran", "sub_terran", "minimal_terran", "barren", "habitat"];
const CLASS = { scout: 0, corvette: 1, cruiser: 2, dreadnought: 3, transport: 0, patrol_boat: 1, gunboat: 2, monitor: 3 };

const svg = (w, h, body, vb) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${vb || `0 0 ${w} ${h}`}">${body}</svg>`;
const pts = p => p.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
export const smooth = p => {                // closed Catmull-Rom curve through the points
  let d = `M${p[0][0]},${p[0][1]}`;
  for (let i = 0; i < p.length; i++) {
    const p0 = p[(i - 1 + p.length) % p.length], p1 = p[i], p2 = p[(i + 1) % p.length], p3 = p[(i + 2) % p.length];
    d += ` C${p1[0] + (p2[0] - p0[0]) / 6},${p1[1] + (p2[1] - p0[1]) / 6} ${p2[0] - (p3[0] - p1[0]) / 6},${p2[1] - (p3[1] - p1[1]) / 6} ${p2[0]},${p2[1]}`;
  }
  return d + "Z";
};
let uid = 0;
const id = p => `${p}${++uid}`;
const rnd = (seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647)(42);

// Race emblem outlines shared by all sets (each set draws them its own way). The shapes differ, not only the colors
// (R40-7), and none copies an existing emblem.
const EMBLEM = {
  beavers: "M16 3 L27 9 L27 23 L16 29 L5 23 L5 9 Z M10 12 L16 15 L22 12 M10 17 L16 20 L22 17 M10 22 L16 25 L22 22",    // hexagon with stacked chevrons (builders)
  bwbach: "M16 4 C24 4 28 10 28 16 C28 23 22 28 16 28 C10 28 7 23 7 18 C7 13 11 10 16 10 C20 10 23 13 23 17 C23 20 20 23 17 23 C14 23 12 21 12 18",  // hearth spiral
  alp: "M3 26 L11 10 L16 18 L21 6 L29 26 Z M11 10 L13 14 M21 6 L24 12",                                                // three peaks
  badgers: "M16 3 L28 8 L26 20 L16 29 L6 20 L4 8 Z M11 7 L11 24 M16 4 L16 28 M21 7 L21 24",                           // striped shield
  human: "M16 4 A12 12 0 1 1 15.9 4 Z M16 12 A4 4 0 1 1 15.9 12 Z M4 16 L28 16",                                      // orbit ring
};

// ---------------------------------------------------------------------------------------------------------------------
// Minimalistic: flat, clean, quiet. The default.
const minimal = {
  id: "minimal", name: "Minimalistic",
  font: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
  ui: { bg: "#0d1117", panel: "#161b22", border: "#30363d", text: "#e6edf3", muted: "#8b949e", accent: "#58a6ff", ok: "#3fb950", err: "#f85149", button: "#21262d", buttonText: "#e6edf3" },
  starColors: { blue: "#58a6ff", green: "#3fb950", yellow: "#e3b341", orange: "#f0883e", red: "#f85149" },
  background: (w, h) => `<rect width="${w}" height="${h}" fill="#0d1117"/>`,
  cloud: p => `<path d="${smooth(p)}" fill="#1f2a3a" opacity=".85"/>`,
  star(color, r = 6) { return `<circle r="${r}" fill="${this.starColors[color]}"/>`; },
  ship(type, color, s = 28) {
    const c = CLASS[type], k = 0.55 + 0.15 * c;
    let b;
    if (type === "transport") b = `<rect x="7" y="10" width="14" height="8" rx="4" fill="${color}"/>`;
    else if (["patrol_boat", "gunboat", "monitor"].includes(type))
      b = `<rect x="6" y="6" width="16" height="16" rx="3" fill="none" stroke="${color}" stroke-width="2"/>` +
        Array.from({ length: c }, (_, i) => `<rect x="${9 + i * 4}" y="10" width="2" height="8" fill="${color}"/>`).join("");
    else b = `<polygon points="${pts([[14, 14 - 10 * k], [14 + 7 * k, 14 + 8 * k], [14, 14 + 4 * k], [14 - 7 * k, 14 + 8 * k]])}" fill="${color}"/>` +
      (type === "scout" ? "" : Array.from({ length: c - 1 }, (_, i) => `<circle cx="${14}" cy="${18 + i * 3}" r="1" fill="#0d1117"/>`).join(""));
    return svg(s, s, b, "0 0 28 28");
  },
  emblem(race, color, s = 32) { return svg(s, s, `<path d="${EMBLEM[race]}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`, "0 0 32 32"); },
  planet(type, s = 28) {
    const f = { terran: "#3fb950", sub_terran: "#a5d6a7", minimal_terran: "#8b949e", barren: "#484f58" }[type];
    return svg(s, s, `<circle cx="14" cy="14" r="9" fill="${f}"/>` + (type === "terran" ? `<path d="M8 12 Q14 9 20 13" stroke="#0d1117" stroke-width="1.5" fill="none"/>` : ""), "0 0 28 28");
  },
  colony: color => `<circle r="3.5" fill="${color}" stroke="#0d1117" stroke-width="1.5"/>`,
  fleet: (color, label) => `<g><rect x="-9" y="-7" width="18" height="14" rx="3" fill="${color}"/><text y="4" text-anchor="middle" font-size="10" font-weight="600" fill="#0d1117">${label}</text></g>`,
  post: (color, label) => `<g><path d="M-9.5 -8 H9.5 V1 C9.5 6 4 9 0 10.5 C-4 9 -9.5 6 -9.5 1 Z" fill="#0d1117" stroke="${color}" stroke-width="2"/><text y="4" text-anchor="middle" font-size="10" font-weight="600" fill="${color}">${label}</text></g>`,
  route: p => `<polyline points="${pts(p)}" fill="none" stroke="#58a6ff" stroke-width="1.5" stroke-dasharray="5 4"/>`,
  range: (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="#e3b341" stroke-opacity=".5" stroke-dasharray="6 5"/>`,
  entry: (x, y) => `<circle cx="${x}" cy="${y}" r="7" fill="none" stroke="#8b949e" stroke-width="1.5"/>`,
  label: (x, y, t) => `<text x="${x}" y="${y}" font-size="11" fill="#8b949e">${t}</text>`,
};

// ---------------------------------------------------------------------------------------------------------------------
// Hi-tech / futuristic: thin luminous lines on black, grid, angular hulls, glow.
const hitech = {
  id: "hitech", name: "Hi-tech / futuristic",
  font: "'DejaVu Sans Mono', 'Consolas', 'Menlo', monospace",
  ui: { bg: "#03060c", panel: "#07111d", border: "#0ff3", text: "#cdf7ff", muted: "#5fa8b8", accent: "#00e5ff", ok: "#39ff9c", err: "#ff3d71", button: "#062433", buttonText: "#00e5ff" },
  starColors: { blue: "#4dc9ff", green: "#39ff9c", yellow: "#ffe76a", orange: "#ffa94d", red: "#ff4d6d" },
  background(w, h) {
    const g = id("grid");
    return `<defs><pattern id="${g}" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0 L0 0 0 40" fill="none" stroke="#00e5ff" stroke-opacity=".08"/></pattern>
      <filter id="glow"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
      <rect width="${w}" height="${h}" fill="#03060c"/><rect width="${w}" height="${h}" fill="url(#${g})"/>`;
  },
  cloud: p => `<path d="${smooth(p)}" fill="#00e5ff" fill-opacity=".05" stroke="#00e5ff" stroke-opacity=".35" stroke-dasharray="2 3"/>`,
  star(color, r = 6) {
    const c = this.starColors[color];
    return `<g filter="url(#glow)"><circle r="${r * 0.6}" fill="${c}"/><circle r="${r + 3}" fill="none" stroke="${c}" stroke-width=".8" stroke-dasharray="3 2"/>
      <path d="M${-r - 6} 0 H${-r - 2} M${r + 2} 0 H${r + 6} M0 ${-r - 6} V${-r - 2} M0 ${r + 2} V${r + 6}" stroke="${c}" stroke-width=".8"/></g>`;
  },
  ship(type, color, s = 28) {
    const c = CLASS[type], k = 0.6 + 0.14 * c;
    let b;
    if (type === "transport") b = `<path d="M7 11 H19 L22 14 L19 17 H7 Z M10 11 V17 M14 11 V17" fill="none" stroke="${color}" stroke-width="1.3"/>`;
    else if (["patrol_boat", "gunboat", "monitor"].includes(type))
      b = `<polygon points="${pts([0, 1, 2, 3, 4, 5].map(i => [14 + 9 * Math.cos(i * Math.PI / 3), 14 + 9 * Math.sin(i * Math.PI / 3)]))}" fill="none" stroke="${color}" stroke-width="1.3"/>` +
        Array.from({ length: c }, (_, i) => `<circle cx="14" cy="14" r="${2 + i * 2.2}" fill="none" stroke="${color}" stroke-width=".9"/>`).join("");
    else {
      const w = 8 * k, L = 11 * k;
      b = `<path d="M14 ${14 - L} L${14 + w} ${14 + L * 0.7} L14 ${14 + L * 0.35} L${14 - w} ${14 + L * 0.7} Z" fill="${color}" fill-opacity=".15" stroke="${color}" stroke-width="1.3"/>` +
        (c >= 2 ? `<path d="M14 ${14 - L * 0.5} V${14 + L * 0.3}" stroke="${color}" stroke-width=".9"/>` : "") +
        (c >= 3 ? `<path d="M${14 - w * 0.6} ${14 + L * 0.2} H${14 + w * 0.6}" stroke="${color}" stroke-width=".9"/>` : "");
    }
    const g = id("sg");
    return svg(s, s, `<defs><filter id="${g}"><feGaussianBlur stdDeviation=".8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs><g filter="url(#${g})">${b}</g>`, "0 0 28 28");
  },
  emblem(race, color, s = 32) {
    const g = id("eg");
    return svg(s, s, `<defs><filter id="${g}"><feGaussianBlur stdDeviation="1" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
      <rect x="1" y="1" width="30" height="30" fill="none" stroke="${color}" stroke-opacity=".35" stroke-dasharray="4 2"/>
      <path d="${EMBLEM[race]}" fill="none" stroke="${color}" stroke-width="1.4" filter="url(#${g})"/>`, "0 0 32 32");
  },
  planet(type, s = 28) {
    const f = { terran: "#39ff9c", sub_terran: "#4dc9ff", minimal_terran: "#5fa8b8", barren: "#36505a" }[type];
    return svg(s, s, `<circle cx="14" cy="14" r="9" fill="none" stroke="${f}" stroke-width="1.3"/><ellipse cx="14" cy="14" rx="12" ry="3.5" fill="none" stroke="${f}" stroke-opacity=".6"/>` +
      (type === "terran" || type === "sub_terran" ? `<circle cx="14" cy="14" r="5" fill="${f}" fill-opacity=".3"/>` : ""), "0 0 28 28");
  },
  colony: color => `<rect x="-3.5" y="-3.5" width="7" height="7" transform="rotate(45)" fill="none" stroke="${color}" stroke-width="1.6"/>`,
  fleet: (color, label) => `<g filter="url(#glow)"><path d="M-10 -7 H6 L10 -3 V7 H-10 Z" fill="#03060c" stroke="${color}"/><text x="-1" y="4" text-anchor="middle" font-size="9" fill="${color}" font-family="monospace">${label}</text></g>`,
  post: (color, label) => `<g filter="url(#glow)"><path d="M-9.5 -8 H9.5 V1 C9.5 6 4 9 0 10.5 C-4 9 -9.5 6 -9.5 1 Z" fill="${color}"/><text y="4" text-anchor="middle" font-size="9" font-weight="700" fill="#03060c" font-family="monospace">${label}</text></g>`,
  route: p => `<polyline points="${pts(p)}" fill="none" stroke="#00e5ff" stroke-width="1" stroke-dasharray="1 3" stroke-linecap="round"/><polyline points="${pts(p)}" fill="none" stroke="#00e5ff" stroke-opacity=".25" stroke-width="4"/>`,
  range: (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#00e5ff" fill-opacity=".03" stroke="#00e5ff" stroke-opacity=".4" stroke-dasharray="10 3 2 3"/>`,
  entry: (x, y) => `<g stroke="#5fa8b8" fill="none"><rect x="${x - 7}" y="${y - 7}" width="14" height="14"/><path d="M${x - 11} ${y} H${x + 11} M${x} ${y - 11} V${y + 11}" stroke-opacity=".5"/></g>`,
  label: (x, y, t) => `<text x="${x}" y="${y}" font-size="10" fill="#5fa8b8" font-family="monospace" letter-spacing="1">${t.toUpperCase()}</text>`,
};

// ---------------------------------------------------------------------------------------------------------------------
// Retro-SF: 1950s pulp: deep purple space, round finned rockets, saucers, chunky outlines, warm glow.
const retro = {
  id: "retro", name: "Retro-SF",
  font: "'Trebuchet MS', 'Verdana', 'DejaVu Sans', sans-serif",
  ui: { bg: "#1a1033", panel: "#251747", border: "#ff8f3f66", text: "#ffeccc", muted: "#c9a7e8", accent: "#ff8f3f", ok: "#8cff66", err: "#ff4f6d", button: "#ff8f3f", buttonText: "#1a1033" },
  starColors: { blue: "#7fd4ff", green: "#8cff66", yellow: "#ffe066", orange: "#ffa64d", red: "#ff5c5c" },
  background(w, h) {
    const g = id("neb");
    let dots = "";
    for (let i = 0; i < 140; i++) dots += `<circle cx="${(rnd() * w).toFixed(0)}" cy="${(rnd() * h).toFixed(0)}" r="${(rnd() * 1.1 + .2).toFixed(1)}" fill="#fff" opacity="${(rnd() * .6 + .2).toFixed(2)}"/>`;
    return `<defs><radialGradient id="${g}" cx="30%" cy="35%" r="80%"><stop offset="0" stop-color="#3b1f6e"/><stop offset=".6" stop-color="#1a1033"/><stop offset="1" stop-color="#0d0820"/></radialGradient></defs>
      <rect width="${w}" height="${h}" fill="url(#${g})"/>${dots}`;
  },
  cloud: p => `<path d="${smooth(p)}" fill="#ff6fb5" fill-opacity=".16" stroke="#ff6fb5" stroke-opacity=".35" stroke-width="2"/>`,
  star(color, r = 6) {
    const c = this.starColors[color], R = r * 1.9;
    const spikes = Array.from({ length: 8 }, (_, i) => { const a = i * Math.PI / 4, L = i % 2 ? R * .55 : R; return `${Math.cos(a) * L},${Math.sin(a) * L} ${Math.cos(a + Math.PI / 8) * r * .45},${Math.sin(a + Math.PI / 8) * r * .45}`; }).join(" ");
    return `<circle r="${R}" fill="${c}" opacity=".18"/><polygon points="${spikes}" fill="${c}" stroke="#1a1033" stroke-width="1"/>`;
  },
  ship(type, color, s = 28) {
    const c = CLASS[type], o = `stroke="#1a1033" stroke-width="1.4"`;
    let b;
    if (type === "scout") b = `<ellipse cx="14" cy="16" rx="11" ry="3.5" fill="${color}" ${o}/><path d="M9 15 Q14 6 19 15" fill="#bfe9ff" ${o}/>`;    // saucer
    else if (type === "transport") b = `<path d="M14 3 Q22 9 21 20 L7 20 Q6 9 14 3 Z" fill="${color}" ${o}/><circle cx="14" cy="10" r="2" fill="#bfe9ff" ${o}/><circle cx="14" cy="15" r="2" fill="#bfe9ff" ${o}/><path d="M7 20 L5 25 L10 21 M21 20 L23 25 L18 21" fill="${color}" ${o}/>`;
    else if (["patrol_boat", "gunboat", "monitor"].includes(type))
      b = `<circle cx="14" cy="14" r="5" fill="${color}" ${o}/>` + Array.from({ length: c }, (_, i) => `<ellipse cx="14" cy="14" rx="${8 + i * 2.5}" ry="${3 + i}" fill="none" stroke="${color}" stroke-width="1.6" transform="rotate(${-20 + i * 20} 14 14)"/>`).join("");
    else {
      const h = 14 + 4 * c, w = 3 + c, top = 14 - h / 2;
      b = `<path d="M14 ${top} Q${14 + w * 1.6} ${top + h * .35} ${14 + w} ${top + h} L${14 - w} ${top + h} Q${14 - w * 1.6} ${top + h * .35} 14 ${top} Z" fill="${color}" ${o}/>` +
        `<path d="M${14 - w} ${top + h - 5} L${14 - w - 4} ${top + h + 2} L${14 - w + 1} ${top + h} Z M${14 + w} ${top + h - 5} L${14 + w + 4} ${top + h + 2} L${14 + w - 1} ${top + h} Z" fill="#ff8f3f" ${o}/>` +
        `<circle cx="14" cy="${top + h * .38}" r="${1.4 + c * .3}" fill="#bfe9ff" ${o}/>` +
        (c >= 3 ? `<path d="M${14 - 2} ${top + h + 1} L14 ${top + h + 4} L${14 + 2} ${top + h + 1}" fill="#ffe066"/>` : "");
    }
    return svg(s, s, b, "0 0 28 28");
  },
  emblem(race, color, s = 32) {
    return svg(s, s, `<circle cx="16" cy="16" r="15" fill="#251747" stroke="${color}" stroke-width="2"/>
      <g transform="translate(4 4) scale(.75)"><path d="${EMBLEM[race]}" fill="none" stroke="${color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></g>`, "0 0 32 32");
  },
  planet(type, s = 28) {
    const f = { terran: ["#4fb3ff", "#8cff66"], sub_terran: ["#c9a7e8", "#8cd9a0"], minimal_terran: ["#d9a066", "#a87a4d"], barren: ["#8a7f99", "#5e5470"] }[type];
    const g = id("pl");
    return svg(s, s, `<defs><radialGradient id="${g}" cx="35%" cy="35%"><stop offset="0" stop-color="${f[0]}"/><stop offset="1" stop-color="${f[1]}"/></radialGradient></defs>
      <circle cx="14" cy="14" r="9" fill="url(#${g})" stroke="#1a1033" stroke-width="1.4"/>` + (type === "sub_terran" || type === "terran" ? `<ellipse cx="14" cy="14" rx="13" ry="3" fill="none" stroke="#ffe066" stroke-width="1.2" transform="rotate(-18 14 14)"/>` : ""), "0 0 28 28");
  },
  colony: color => `<path d="M0 -6 L1.8 -1.8 L6 0 L1.8 1.8 L0 6 L-1.8 1.8 L-6 0 L-1.8 -1.8 Z" fill="${color}" stroke="#1a1033"/>`,
  fleet: (color, label) => `<g><circle r="9" fill="${color}" stroke="#1a1033" stroke-width="2"/><text y="4" text-anchor="middle" font-size="10" font-weight="700" fill="#1a1033">${label}</text></g>`,
  post: (color, label) => `<g><path d="M-9.5 -8 H9.5 V1 C9.5 6 4 9 0 10.5 C-4 9 -9.5 6 -9.5 1 Z" fill="#1a1033" stroke="${color}" stroke-width="2.5"/><text y="4" text-anchor="middle" font-size="10" font-weight="700" fill="${color}">${label}</text></g>`,
  route: p => `<polyline points="${pts(p)}" fill="none" stroke="#ffe066" stroke-width="2.5" stroke-dasharray="0.1 7" stroke-linecap="round"/>`,
  range: (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="#ff8f3f" stroke-opacity=".55" stroke-width="2" stroke-dasharray="14 8"/>`,
  entry: (x, y) => `<g><circle cx="${x}" cy="${y}" r="8" fill="none" stroke="#ff8f3f" stroke-width="2"/><circle cx="${x}" cy="${y}" r="3" fill="#ff8f3f"/></g>`,
  label: (x, y, t) => `<text x="${x}" y="${y}" font-size="11" font-style="italic" fill="#ffeccc">${t}</text>`,
};

// ---------------------------------------------------------------------------------------------------------------------
// Nautical / parchment: an old sea chart: aged paper, ink lines, compass-rose stars, sailing hulls, rhumb lines.
const parchment = {
  id: "parchment", name: "Nautical / parchment",
  font: "Georgia, 'Palatino Linotype', 'Book Antiqua', 'DejaVu Serif', serif",
  ui: { bg: "#efe2c4", panel: "#f6ecd6", border: "#8b6b3e", text: "#3b2a14", muted: "#7a6243", accent: "#8b2e16", ok: "#2f6b2f", err: "#a3201a", button: "#5a3d1e", buttonText: "#f6ecd6" },
  starColors: { blue: "#2e5a8a", green: "#3d6b35", yellow: "#c9970f", orange: "#c0601a", red: "#9e2a1c" },
  // A light set needs darker player colors than the dark sets (same hues).
  players: { beavers: "#7a4a1f", bwbach: "#4a5568", alp: "#1f7a46", badgers: "#a3201a", human: "#6b3fa0" },
  background(w, h) {
    const g = id("paper"), f = id("tex");
    let rh = "";
    const cx = w * .72, cy = h * .3;
    for (let i = 0; i < 16; i++) { const a = i * Math.PI / 8; rh += `<line x1="${cx}" y1="${cy}" x2="${cx + Math.cos(a) * w * 1.2}" y2="${cy + Math.sin(a) * w * 1.2}" stroke="#8b6b3e" stroke-opacity=".18" stroke-width=".7"/>`; }
    return `<defs><radialGradient id="${g}" cx="50%" cy="50%" r="75%"><stop offset="0" stop-color="#f4e8cc"/><stop offset=".75" stop-color="#e6d3a8"/><stop offset="1" stop-color="#c9ad78"/></radialGradient>
      <filter id="${f}"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="3"/><feColorMatrix values="0 0 0 0 .45  0 0 0 0 .33  0 0 0 0 .18  0 0 0 .10 0"/></filter></defs>
      <rect width="${w}" height="${h}" fill="url(#${g})"/><rect width="${w}" height="${h}" filter="url(#${f})"/>${rh}
      <rect x="6" y="6" width="${w - 12}" height="${h - 12}" fill="none" stroke="#5a3d1e" stroke-width="2"/><rect x="10" y="10" width="${w - 20}" height="${h - 20}" fill="none" stroke="#5a3d1e" stroke-width=".7"/>`;
  },
  cloud(p) {
    const h = id("hatch");
    return `<defs><pattern id="${h}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><line x1="0" y1="0" x2="0" y2="6" stroke="#5a3d1e" stroke-opacity=".35" stroke-width="1"/></pattern></defs>
      <path d="${smooth(p)}" fill="url(#${h})" stroke="#5a3d1e" stroke-opacity=".6" stroke-width="1.2" stroke-dasharray="1 2"/>`;
  },
  star(color, r = 6) {
    const c = this.starColors[color], R = r * 1.7;
    const rose = Array.from({ length: 8 }, (_, i) => { const a = i * Math.PI / 4 - Math.PI / 2, L = i % 2 ? R * .6 : R, b = a + Math.PI / 2;
      return `<polygon points="0,0 ${Math.cos(a) * L},${Math.sin(a) * L} ${Math.cos(b) * r * .3},${Math.sin(b) * r * .3}" fill="${i % 2 ? "#f6ecd6" : c}" stroke="#3b2a14" stroke-width=".6"/>`; }).join("");
    return `<circle r="${R * .55}" fill="none" stroke="#3b2a14" stroke-width=".6"/>${rose}<circle r="${r * .55}" fill="${c}" stroke="#3b2a14" stroke-width=".7"/>`;
  },
  ship(type, color, s = 28) {
    const c = CLASS[type], ink = `stroke="#3b2a14" stroke-width="1"`;
    let b;
    if (["patrol_boat", "gunboat", "monitor"].includes(type))      // forts: one to three towers
      b = `<path d="M5 22 H23 V18 H5 Z" fill="${color}" ${ink}/>` + Array.from({ length: c }, (_, i) => { const x = 14 + (i - (c - 1) / 2) * 6;
        return `<path d="M${x - 2.5} 18 V10 H${x - 1.5} V8.5 H${x - .5} V10 H${x + .5} V8.5 H${x + 1.5} V10 H${x + 2.5} V18" fill="#f6ecd6" ${ink}/>`; }).join("");
    else if (type === "transport") b = `<path d="M4 17 H24 L21 22 H7 Z" fill="${color}" ${ink}/><rect x="9" y="12" width="10" height="5" fill="#f6ecd6" ${ink}/>`;   // barge
    else {
      const masts = Math.max(1, c), len = 14 + 3 * c;
      b = `<path d="M${14 - len / 2} 19 H${14 + len / 2} L${14 + len / 2 - 3} 23 H${14 - len / 2 + 3} Z" fill="${color}" ${ink}/>` +
        Array.from({ length: masts }, (_, i) => { const x = 14 + (i - (masts - 1) / 2) * (len / (masts + 1)), hgt = type === "scout" ? 8 : 11 - Math.abs(i - (masts - 1) / 2) * 2;
          return `<line x1="${x}" y1="19" x2="${x}" y2="${19 - hgt - 2}" ${ink}/><path d="M${x} ${19 - hgt - 1} Q${x + 4.5} ${19 - hgt / 2 - 1} ${x} ${18}" fill="#f6ecd6" ${ink}/>`; }).join("") +
        `<path d="M${14 + len / 2 - 1} ${19 - 13} l2 1 l-2 1" fill="${color}"/>`;
    }
    return svg(s, s, b, "0 0 28 28");
  },
  emblem(race, color, s = 32) {
    return svg(s, s, `<path d="M4 3 H28 V18 Q28 27 16 30 Q4 27 4 18 Z" fill="#f6ecd6" stroke="#3b2a14" stroke-width="1.2"/>
      <g transform="translate(6.5 6) scale(.6)"><path d="${EMBLEM[race]}" fill="none" stroke="${color}" stroke-width="2.6" stroke-linejoin="round"/></g>`, "0 0 32 32");
  },
  planet(type, s = 28) {
    const f = { terran: "#6b8f4e", sub_terran: "#a3b18a", minimal_terran: "#c2a878", barren: "#9c8a6e" }[type];
    return svg(s, s, `<circle cx="14" cy="14" r="9" fill="${f}" stroke="#3b2a14"/><path d="M5 14 H23 M14 5 V23" stroke="#3b2a14" stroke-opacity=".35" stroke-width=".6"/>` +
      (type === "terran" ? `<path d="M8 10 q3 -2 5 1 q2 2 5 0 M9 17 q3 2 6 -1" fill="none" stroke="#3b2a14" stroke-width=".8"/>` : ""), "0 0 28 28");
  },
  colony: color => `<g><path d="M0 -7 V3" stroke="#3b2a14" stroke-width="1"/><path d="M0 -7 L6 -5 L0 -3 Z" fill="${color}" stroke="#3b2a14" stroke-width=".6"/></g>`,
  fleet: (color, label) => `<g><circle r="8.5" fill="#f6ecd6" stroke="#3b2a14"/><circle r="6.5" fill="none" stroke="${color}" stroke-width="2"/><text y="3.5" text-anchor="middle" font-size="9" font-family="Georgia, serif" fill="#3b2a14">${label}</text></g>`,
  post: (color, label) => `<g><path d="M-9.5 -8 H9.5 V1 C9.5 6 4 9 0 10.5 C-4 9 -9.5 6 -9.5 1 Z" fill="#f6ecd6" stroke="#3b2a14"/><path transform="scale(.76)" d="M-9.5 -8 H9.5 V1 C9.5 6 4 9 0 10.5 C-4 9 -9.5 6 -9.5 1 Z" fill="none" stroke="${color}" stroke-width="2.4"/><text y="3.5" text-anchor="middle" font-size="9" font-family="Georgia, serif" fill="#3b2a14">${label}</text></g>`,
  route: p => `<polyline points="${pts(p)}" fill="none" stroke="#8b2e16" stroke-width="1.4" stroke-dasharray="7 3 1 3"/>`,
  range: (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="#8b2e16" stroke-opacity=".45" stroke-width="1" stroke-dasharray="2 3"/>`,
  entry: (x, y) => `<g stroke="#3b2a14" fill="none"><circle cx="${x}" cy="${y}" r="7"/><path d="M${x - 4} ${y - 4} L${x + 4} ${y + 4} M${x + 4} ${y - 4} L${x - 4} ${y + 4}"/></g>`,
  label: (x, y, t) => `<text x="${x}" y="${y}" font-size="11" font-style="italic" font-family="Georgia, serif" fill="#3b2a14">${t}</text>`,
};

// Carriers are a big hull with boats on deck, habitat ships a freighter with a ring; a habitat is a ringed station. Built from what each set has.
const over = (pic, more) => pic.replace(/<\/svg>$/, more + "</svg>");
for (const a of [minimal, hitech, retro, parchment]) {
  const ship = a.ship, planet = a.planet, line = { minimal: "#0d1117", hitech: "#07111d", retro: "#1a1033", parchment: "#3b2a14" }[a.id];
  a.ship = function (type, color, s = 28) {
    if (type === "carrier") return over(ship.call(this, "dreadnought", color, s), [5, 11, 17].map(x => `<rect x="${x}" y="21" width="5" height="5" rx="1" fill="${color}" stroke="${line}"/>`).join(""));
    if (type === "habitat_ship") return over(ship.call(this, "transport", color, s), `<circle cx="14" cy="14" r="10.5" fill="none" stroke="${color}" stroke-width="1.6" stroke-dasharray="6 3"/>`);
    return ship.call(this, type, color, s);
  };
  a.planet = function (type, s = 28) {
    if (type !== "habitat") return planet.call(this, type, s);
    const c = this.ui.accent;
    return svg(s, s, `<circle cx="14" cy="14" r="9.5" fill="none" stroke="${c}" stroke-width="2.4"/><path d="M14 4.5 V23.5 M4.5 14 H23.5" stroke="${c}" stroke-width="1.2"/><circle cx="14" cy="14" r="3" fill="${c}"/>`, "0 0 28 28");
  };
}
export const ART_SETS = [minimal, hitech, retro, parchment];
