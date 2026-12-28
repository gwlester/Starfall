// A creator's theme (ToDo item 11) as an art set: the base set with the theme's colors, font, styles and pictures.
// The pictures arrive cleaned by the server (Server/app/themecheck.py: an allow-list of SVG elements and attributes,
// nothing outside the picture), always as `<svg xmlns="..." viewBox="...">...</svg>`; nothing else is drawn from a theme.
import { ART_SETS, smooth } from './sets.js';
import type { Json } from '../api.ts';

/** The safe font list (the same names and stacks as Server/app/themecheck.py FONTS). */
export const FONTS: Record<string, string> = {
	sans: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
	serif: "Georgia, 'Palatino Linotype', 'Book Antiqua', 'DejaVu Serif', serif",
	mono: "'DejaVu Sans Mono', Consolas, Menlo, monospace",
	rounded: "'Trebuchet MS', Verdana, 'DejaVu Sans', sans-serif",
	typewriter: "'Courier New', Courier, 'Nimbus Mono PS', monospace",
	condensed: "'Arial Narrow', 'Roboto Condensed', 'DejaVu Sans Condensed', sans-serif"
};

type Pic = { vb: string; attrs: string; body: string };
const SVG_RE = /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="([-0-9. ]+)"([^>]*)>([\s\S]*)<\/svg>$/;

/** A cleaned picture split into its view box, root attributes and contents (null when it is not in that form). */
export function parsePicture(svg: unknown): Pic | null {
	const m = typeof svg === 'string' ? SVG_RE.exec(svg) : null;
	return m ? { vb: m[1], attrs: m[2], body: m[3] } : null;
}
const esc = (v: string) => String(v).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);
const num = (v: unknown, d: number) => (typeof v === 'number' && Number.isFinite(v) ? v : d);
const pts = (p: number[][]) => p.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');

/** An art set object for a theme (same functions as the built-in sets). */
export function themeArt(t: Json): Json {
	const B: Json = ART_SETS.find((a) => a.id === t.base) || ART_SETS[0];
	const pics: Record<string, Pic> = {};
	for (const [k, v] of Object.entries(t.pictures || {})) {
		const p = parsePicture(v);
		if (p) pics[k] = p;
	}
	const place = (p: Pic, x: number, y: number, w: number, h: number, color: string, extra = '') =>
		`<svg x="${x}" y="${y}" width="${w}" height="${h}" viewBox="${p.vb}" overflow="visible" color="${esc(color)}"${extra}${p.attrs}>${p.body}</svg>`;
	const box = (p: Pic, s: number, color: string) =>
		`<svg xmlns="http://www.w3.org/2000/svg" width="${s}" height="${s}" viewBox="${p.vb}" color="${esc(color)}"${p.attrs}>${p.body}</svg>`;
	const ui = { ...B.ui, ...(t.ui || {}) };
	const has = (o: Json) => o && Object.keys(o).length > 0;
	const art: Json = {
		id: `theme:${t.id || 'draft'}`, name: t.name, light: t.light ?? B.id === 'parchment',
		font: FONTS[t.font] || B.font, ui,
		starColors: { ...B.starColors, ...(t.starColors || {}) },
		players: has(t.players) ? { ...(B.players || {}), ...t.players } : B.players,
		background(w: number, h: number) {
			if (!pics.background && !t.ui?.bg) return B.background(w, h);
			const defs = (B.background(w, h).match(/<defs>[\s\S]*?<\/defs>/) || [''])[0]; // filters the base set's stars use
			return `${defs}<rect width="${w}" height="${h}" fill="${esc(ui.bg)}"/>` + (pics.background ? place(pics.background, 0, 0, w, h, ui.text, ' preserveAspectRatio="xMidYMid slice"') : '');
		},
		cloud(p: number[][]) {
			const c = t.cloud;
			if (!has(c)) return B.cloud(p);
			return `<path d="${smooth(p)}" fill="${esc(c.fill || 'none')}" fill-opacity="${num(c.fill_opacity, 0.2)}" stroke="${esc(c.stroke || 'none')}" stroke-opacity="${num(c.stroke_opacity, 0.5)}"${c.dash && c.dash !== 'none' ? ` stroke-dasharray="${esc(c.dash)}"` : ''}/>`;
		},
		star(color: string, r = 6) {
			return pics.star ? place(pics.star, -r * 1.4, -r * 1.4, r * 2.8, r * 2.8, this.starColors[color]) : B.star.call(this, color, r);
		},
		ship(type: string, color: string, s = 28) {
			const p = pics[`ship_${type}`];
			return p ? box(p, s, color) : B.ship(type, color, s);
		},
		emblem(race: string, color: string, s = 32) {
			const p = pics[`emblem_${race}`];
			return p ? box(p, s, color) : B.emblem(race, color, s);
		},
		planet(type: string, s = 28) {
			const p = pics[`planet_${type}`];
			return p ? box(p, s, ui.text) : B.planet(type, s);
		},
		colony(color: string) {
			return pics.colony ? place(pics.colony, -6, -6, 12, 12, color) : B.colony(color);
		},
		fleet(color: string, label: string) {
			if (!pics.fleet) return B.fleet(color, label);
			return `<g>${place(pics.fleet, -11, -8, 22, 16, color)}<text y="4" text-anchor="middle" font-size="10" font-weight="600" fill="${esc(ui.bg)}">${esc(label)}</text></g>`;
		},
		post(color: string, label: string) {
			return B.post(color, label);
		},
		route(p: number[][]) {
			const c = t.route;
			if (!has(c)) return B.route(p);
			return `<polyline points="${pts(p)}" fill="none" stroke="${esc(c.color || ui.accent)}" stroke-width="${num(c.width, 1.5)}"${c.dash && c.dash !== 'none' ? ` stroke-dasharray="${esc(c.dash)}"` : ''}/>`;
		},
		range(x: number, y: number, r: number) {
			const c = t.range;
			if (!has(c)) return B.range(x, y, r);
			return `<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${esc(c.color || ui.accent)}" stroke-opacity="${num(c.opacity, 0.5)}"${c.dash && c.dash !== 'none' ? ` stroke-dasharray="${esc(c.dash)}"` : ''}/>`;
		},
		entry(x: number, y: number) {
			return pics.entry ? place(pics.entry, x - 8, y - 8, 16, 16, ui.muted) : B.entry(x, y);
		},
		label: (x: number, y: number, s: string) => B.label(x, y, s)
	};
	return art;
}
