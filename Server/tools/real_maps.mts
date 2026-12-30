// Builds the real-star maps (ToDo item 10) into Server/data/maps/real-*.json.
//
// Run from the repository root:  node Server/tools/real_maps.mts [map-id ...]
// Catalogues are downloaded once into Server/tools/cache/ (not committed):
//   - HYG database v4.1 (astronexus/HYG-Database, CC BY-SA 4.0): nearby stars with positions and spectral types;
//   - ESA Gaia DR3 (gea.esac.esa.int TAP, CC BY-SA 3.0 IGO): star clusters and the Large Magellanic Cloud.
// The maps carry the credit in their description; Server/data/maps/README.md says how they may be reused.
//
// Each map: pick the stars, flatten them (seen from above the Milky Way's plane, or as seen in the sky for distant
// groups), scale them like generated maps (2.4 units to the nearest neighbour on average), drop stars closer than
// 1 unit (the fainter goes) and stragglers out of command range, then place entry points evenly along the edge
// (the fairest of many tries), home stars (real type-G stars where possible), the guarded star, and clouds where
// real nebulae are (made-up dust clouds where there are none, and the description says so).

import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { MEAN_GAP, hull, makeClouds, meanNN, pickEntries, pickGuarded, pickHomes, rng, unevenness, unreachable, type MapDisc, type MapStar, type Pt } from '../../Client/src/lib/maps/mapgen.ts';

const HERE = dirname(fileURLToPath(import.meta.url));
const CACHE = join(HERE, 'cache');
const OUT = join(HERE, '..', 'data', 'maps');
const HYG_URL = 'https://raw.githubusercontent.com/astronexus/HYG-Database/main/hyg/CURRENT/hygdata_v41.csv';
const GAIA_TAP = 'https://gea.esac.esa.int/tap-server/tap/async';
const NAME_RE = /^[A-Za-z0-9][A-Za-z0-9 '\-]{1,18}[A-Za-z0-9']$/;
const D2R = Math.PI / 180;

// -- catalogues ------------------------------------------------------------------------------------------------

function csv(text: string): Record<string, string>[] {
	const rows: string[][] = [];
	let row: string[] = [], cell = '', q = false;
	for (let i = 0; i < text.length; i++) {
		const c = text[i];
		if (q) {
			if (c === '"' && text[i + 1] === '"') (cell += '"'), i++;
			else if (c === '"') q = false;
			else cell += c;
		} else if (c === '"') q = true;
		else if (c === ',') row.push(cell), (cell = '');
		else if (c === '\n') row.push(cell), rows.push(row), (row = []), (cell = '');
		else if (c !== '\r') cell += c;
	}
	if (cell || row.length) row.push(cell), rows.push(row);
	const [head, ...body] = rows;
	return body.filter((r) => r.length === head.length).map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
}

async function cached(file: string, fetchIt: () => Promise<string>): Promise<string> {
	mkdirSync(CACHE, { recursive: true });
	const p = join(CACHE, file);
	if (existsSync(p)) return readFileSync(p, 'utf8');
	console.error(`downloading ${file} ...`);
	const t = await fetchIt();
	writeFileSync(p, t);
	return t;
}

type Hyg = { id: string; name: string; type: string | null; ra: number; dec: number; dist: number; mag: number; absmag: number; pmra: number; pmdec: number; g: [number, number, number] };

// ICRS to galactic (x toward the galactic centre, y toward the direction of rotation, z toward the north pole)
const GAL = [[-0.0548755604, -0.8734370902, -0.4838350155], [0.4941094279, -0.444829630, 0.7469822445], [-0.867666149, -0.1980763734, 0.4559837762]];
const toGal = (v: number[]): [number, number, number] => GAL.map((r) => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]) as [number, number, number];
const eq = (raDeg: number, decDeg: number, d: number) => [d * Math.cos(decDeg * D2R) * Math.cos(raDeg * D2R), d * Math.cos(decDeg * D2R) * Math.sin(raDeg * D2R), d * Math.sin(decDeg * D2R)];

/** O, B, A → B; F, G, K, M as they are; white dwarfs, brown dwarfs, carbon and Wolf-Rayet stars left out. */
function typeOf(spect: string, ci: number): string | null {
	const s = spect.trim().replace(/^(esd|sd|d|g|k|c)(?=[OBAFGKM])/, '');
	const c = s[0];
	if (c && 'OBA'.includes(c)) return 'B';
	if (c && 'FGKM'.includes(c)) return c;
	if (c) return null;
	if (!Number.isFinite(ci)) return null;
	return ci < 0.3 ? 'B' : ci < 0.58 ? 'F' : ci < 0.81 ? 'G' : ci < 1.4 ? 'K' : 'M';
}

/** Gaia BP-RP colour to a type (rough, for main-sequence colours). */
const typeOfColour = (bprp: number) => (!Number.isFinite(bprp) ? 'K' : bprp < 0.35 ? 'B' : bprp < 0.75 ? 'F' : bprp < 1.0 ? 'G' : bprp < 1.8 ? 'K' : 'M');

const GREEK: Record<string, string> = { Alp: 'Alpha', Bet: 'Beta', Gam: 'Gamma', Del: 'Delta', Eps: 'Epsilon', Zet: 'Zeta', Eta: 'Eta', The: 'Theta', Iot: 'Iota', Kap: 'Kappa', Lam: 'Lambda', Mu: 'Mu', Nu: 'Nu', Xi: 'Xi', Omi: 'Omicron', Pi: 'Pi', Rho: 'Rho', Sig: 'Sigma', Tau: 'Tau', Ups: 'Upsilon', Phi: 'Phi', Chi: 'Chi', Psi: 'Psi', Ome: 'Omega' };

function clean(n: string): string {
	const t = n.normalize('NFKD').replace(/[^\x20-\x7e]/g, '').replace(/[+.]/g, ' ').replace(/[^A-Za-z0-9 '\-]/g, '').replace(/\s+/g, ' ').trim();
	return t.slice(0, 20).trim().replace(/[ \-]+$/, '');
}
function hygName(r: Record<string, string>): string {
	const tries = [r.proper];
	if (r.bayer) {
		const [g, k] = r.bayer.split('-');
		tries.push(`${GREEK[g] || g}${k ? ' ' + k : ''} ${r.con}`, `${g}${k ? k : ''} ${r.con}`);
	}
	if (r.flam) tries.push(`${r.flam} ${r.con}`);
	if (r.gl) tries.push(r.gl.replace(/^Gl\s*/, 'Gl ').replace(/^GJ\s*/, 'GJ '));
	if (r.hd) tries.push(`HD ${r.hd}`);
	if (r.hip) tries.push(`HIP ${r.hip}`);
	tries.push(`HYG ${r.id}`);
	for (const t of tries) {
		const c = t ? clean(t) : '';
		if (NAME_RE.test(c)) return c;
	}
	return `HYG ${r.id}`;
}

let hygCache: Hyg[] | null = null;
async function hyg(): Promise<Hyg[]> {
	if (hygCache) return hygCache;
	const text = await cached('hygdata_v41.csv', async () => (await fetch(HYG_URL)).text());
	hygCache = csv(text).map((r) => ({
		id: r.id, name: hygName(r), type: typeOf(r.spect || '', parseFloat(r.ci)), ra: parseFloat(r.ra) * 15, dec: parseFloat(r.dec),
		dist: parseFloat(r.dist), mag: parseFloat(r.mag), absmag: parseFloat(r.absmag), pmra: parseFloat(r.pmra), pmdec: parseFloat(r.pmdec),
		g: toGal([parseFloat(r.x), parseFloat(r.y), parseFloat(r.z)])
	})).filter((s) => Number.isFinite(s.dist) && s.dist < 100000);
	return hygCache;
}

type GaiaRow = { id: string; ra: number; dec: number; plx: number; plxSnr: number; pmra: number; pmdec: number; g: number; bprp: number };
async function gaia(ra: number, dec: number, r: number, gMax: number, where = '', top = 4000): Promise<GaiaRow[]> {
	const q = `SELECT TOP ${top} source_id, ra, dec, parallax, parallax_over_error, pmra, pmdec, phot_g_mean_mag, bp_rp FROM gaiadr3.gaia_source `
		+ `WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',${ra},${dec},${r})) AND phot_g_mean_mag < ${gMax}${where ? ` AND (${where})` : ''} ORDER BY phot_g_mean_mag`;
	const key = createHash('sha1').update(q).digest('hex').slice(0, 12);
	const text = await cached(`gaia-${key}.csv`, async () => {
		// an asynchronous job: wide fields take longer than a synchronous query may
		const body = new URLSearchParams({ REQUEST: 'doQuery', LANG: 'ADQL', FORMAT: 'csv', PHASE: 'RUN', QUERY: q });
		const res = await fetch(GAIA_TAP, { method: 'POST', body, redirect: 'manual' });
		const job = res.headers.get('location');
		if (!job) throw new Error(`Gaia: ${res.status} ${(await res.text()).slice(0, 300)}`);
		for (let t = 0; t < 180; t++) {
			const phase = (await (await fetch(`${job}/phase`)).text()).trim();
			if (phase === 'COMPLETED') return (await fetch(`${job}/results/result`)).text();
			if (phase === 'ERROR' || phase === 'ABORTED') throw new Error(`Gaia job ${phase}: ${(await (await fetch(job)).text()).slice(0, 600)}`);
			await new Promise((r) => setTimeout(r, 5000));
		}
		throw new Error('Gaia: the job took too long');
	});
	return csv(text).map((x) => ({ id: x.source_id, ra: +x.ra, dec: +x.dec, plx: parseFloat(x.parallax), plxSnr: parseFloat(x.parallax_over_error),
		pmra: parseFloat(x.pmra), pmdec: parseFloat(x.pmdec), g: +x.phot_g_mean_mag, bprp: parseFloat(x.bp_rp) }));
}

/** A HYG name for a Gaia star when HYG has a star within 3 arc seconds (bright stars), else null. */
async function hygNameNear(ra: number, dec: number): Promise<string | null> {
	const all = await hyg();
	let best: Hyg | null = null, bd = (3 / 3600) ** 2;
	for (const s of all) {
		const dd = s.dec - dec;
		if (Math.abs(dd) > 0.01) continue;
		const dr = (s.ra - ra) * Math.cos(dec * D2R), d2 = dr * dr + dd * dd;
		if (d2 < bd) (bd = d2), (best = s);
	}
	return best && !best.name.startsWith('HYG') && !best.name.startsWith('HIP') && !best.name.startsWith('HD') ? best.name : null;
}

// -- projections -----------------------------------------------------------------------------------------------

/** As seen in the sky around (ra0, dec0), north up and east to the left; degrees. */
function sky(ra0: number, dec0: number) {
	return (ra: number, dec: number): Pt => {
		const a = (ra - ra0) * D2R, d = dec * D2R, d0 = dec0 * D2R;
		const D = Math.sin(d0) * Math.sin(d) + Math.cos(d0) * Math.cos(d) * Math.cos(a);
		const xi = (Math.cos(d) * Math.sin(a)) / D, eta = (Math.cos(d0) * Math.sin(d) - Math.sin(d0) * Math.cos(d) * Math.cos(a)) / D;
		return [-xi / D2R, -eta / D2R];
	};
}
/** Seen from above the Milky Way's plane (parsecs): the galactic centre to the right. */
const topDown = (g: [number, number, number]): Pt => [g[0], -g[1]];

// -- laying out ------------------------------------------------------------------------------------------------

type Cand = { name: string; type: string; p: Pt };

/** The longest edge of the minimum spanning tree (Prim). */
function longestLink(p: Pt[]): number {
	const n = p.length, inTree = new Array(n).fill(false), best = new Array(n).fill(Infinity);
	best[0] = 0;
	let longest = 0;
	for (let it = 0; it < n; it++) {
		let u = -1;
		for (let i = 0; i < n; i++) if (!inTree[i] && (u < 0 || best[i] < best[u])) u = i;
		inTree[u] = true;
		longest = Math.max(longest, best[u]);
		for (let v = 0; v < n; v++) if (!inTree[v]) best[v] = Math.min(best[v], Math.hypot(p[u][0] - p[v][0], p[u][1] - p[v][1]));
	}
	return longest || 1;
}

/** n of the candidates (in order of preference), scaled to the standard map's spacing, at least 1 unit apart and
 *  all within reach of each other. Returns the stars and the scale (map units per source unit). */
function layout(cands: Cand[], n: number): { stars: Cand[]; k: number } {
	let chosen = cands.slice(0, n), next = n, k = 1;
	for (let pass = 0; pass < 600; pass++) {
		// the usual spacing, but closer for clumpy groups so the longest link between neighbours stays within reach
		const k1 = MEAN_GAP / meanNN(chosen.map((c) => c.p)), k2 = 7 / longestLink(chosen.map((c) => c.p));
		k = k2 < k1 && k2 > 0.5 * k1 ? k2 : k1;
		const sp = chosen.map((c) => [c.p[0] * k, c.p[1] * k] as Pt);
		const drop = new Set<number>();
		for (let i = 0; i < sp.length; i++)
			for (let j = 0; j < i; j++)
				if (!drop.has(j) && !drop.has(i) && Math.hypot(sp[i][0] - sp[j][0], sp[i][1] - sp[j][1]) < 1.02) drop.add(i); // the later (fainter) goes
		// stragglers: keep the biggest group of stars linked by hops of at most 7.5 units
		const keep = chosen.map((_, i) => i).filter((i) => !drop.has(i));
		const groups: number[][] = [], seen = new Set<number>();
		for (const i of keep) {
			if (seen.has(i)) continue;
			const g = [i], todo = [i];
			seen.add(i);
			while (todo.length) {
				const a = todo.pop()!;
				for (const b of keep) if (!seen.has(b) && Math.hypot(sp[a][0] - sp[b][0], sp[a][1] - sp[b][1]) <= 7.5) seen.add(b), g.push(b), todo.push(b);
			}
			groups.push(g);
		}
		const main = new Set(groups.sort((a, b) => b.length - a.length)[0]);
		for (const i of keep) if (!main.has(i)) drop.add(i);
		if (process.env.DEBUG) console.error(`pass ${pass}: ${chosen.length} chosen, ${drop.size} dropped, next ${next}`);
		if (!drop.size && chosen.length >= n) break;
		chosen = chosen.filter((_, i) => !drop.has(i));
		while (chosen.length < n && next < cands.length) chosen.push(cands[next++]);
		if (!drop.size) break;
	}
	return { stars: chosen, k };
}

/** An entry point with no star within 5 units moves next to the nearest corner star of the map's outline (1 unit
 *  outside it), so no player starts out of reach on a long empty edge of a clumpy group. */
function snapEntries(pts: Pt[], ents: Pt[]): Pt[] {
	const h = hull(pts), cx = pts.reduce((a, p) => a + p[0], 0) / pts.length, cy = pts.reduce((a, p) => a + p[1], 0) / pts.length;
	const used = new Set<number>();
	return ents.map((e) => {
		if (pts.some((p) => Math.hypot(p[0] - e[0], p[1] - e[1]) <= 5)) return e;
		let bi = -1;
		h.forEach((v, i) => { if (!used.has(i) && (bi < 0 || Math.hypot(v[0] - e[0], v[1] - e[1]) < Math.hypot(h[bi][0] - e[0], h[bi][1] - e[1]))) bi = i; });
		if (bi < 0) return e;
		used.add(bi);
		const v = h[bi], d = Math.hypot(v[0] - cx, v[1] - cy) || 1;
		return [Math.round((v[0] + (v[0] - cx) / d) * 1000) / 1000, Math.round((v[1] + (v[1] - cy) / d) * 1000) / 1000] as Pt;
	});
}

type Nebula = { name: string; at: Pt; r: number }; // in source units (degrees or parsecs)

/** Discs in the gaps where a nebula is (`count` of them at most), joined into one cloud. */
function nebulaCloud(rnd: ReturnType<typeof rng>, stars: MapStar[], entries: Pt[], c: Pt, R: number, count: number): MapDisc[] {
	const pts: Pt[] = stars.map((s) => [s.x, s.y] as Pt).concat(entries);
	const clear = (x: number, y: number, r: number) => pts.every((p) => Math.hypot(p[0] - x, p[1] - y) > r + 0.35);
	const out: MapDisc[] = [];
	for (let t = 0; t < 2000 && out.length < count; t++) {
		const r = rnd.uniform(0.6, 1.3);
		let x: number, y: number;
		if (!out.length) {
			const a = rnd.uniform(0, 2 * Math.PI), d = R * Math.sqrt(rnd.random());
			(x = c[0] + d * Math.cos(a)), (y = c[1] + d * Math.sin(a));
		} else {
			const o = out[rnd.int(0, out.length - 1)], a = rnd.uniform(0, 2 * Math.PI), d = (o.r + r) * 0.65;
			(x = o.x + d * Math.cos(a)), (y = o.y + d * Math.sin(a));
			if (Math.hypot(x - c[0], y - c[1]) > R + 1) continue;
		}
		if (clear(x, y, r)) out.push({ x: Math.round(x * 1000) / 1000, y: Math.round(y * 1000) / 1000, r: Math.round(r * 100) / 100 });
	}
	return out;
}

type Region = {
	id: string; name: string; players: number; stars: number; credit: 'HYG' | 'Gaia';
	about: string; guard?: string; madeUpClouds?: boolean;
	pick: () => Promise<{ cands: Cand[]; nebulae: Nebula[] }>;
};

const CREDIT = {
	HYG: 'Star positions and types from the HYG database v4.1 (astronexus, CC BY-SA 4.0).',
	Gaia: 'Star positions and colours from ESA Gaia DR3 (Gaia Collaboration, CC BY-SA 3.0 IGO); names of bright stars from the HYG database (CC BY-SA 4.0); types estimated from colour.'
};

async function build(R: Region) {
	const { cands, nebulae } = await R.pick();
	const { stars: chosen, k } = layout(cands, R.stars);
	const cx = chosen.reduce((s, c) => s + c.p[0], 0) / chosen.length, cy = chosen.reduce((s, c) => s + c.p[1], 0) / chosen.length;
	const used = new Set<string>();
	const stars: MapStar[] = chosen.map((c) => {
		let nm = c.name, i = 2;
		while (used.has(nm.toLowerCase())) nm = `${c.name.slice(0, 17).trim()} ${i++}`;
		used.add(nm.toLowerCase());
		return { name: nm, x: Math.round((c.p[0] - cx) * k * 1000) / 1000, y: Math.round((c.p[1] - cy) * k * 1000) / 1000, type: c.type };
	});
	const pts = stars.map((s) => [s.x, s.y] as Pt);
	// entry points: the fairest of many starting places along the edge
	let ents: Pt[] = [], best = Infinity;
	const h = hull(pts), per = h.reduce((a, v, i) => a + Math.hypot(v[0] - h[(i + 1) % h.length][0], v[1] - h[(i + 1) % h.length][1]), 0);
	for (let t = 0; t < 200; t++) {
		const e = snapEntries(pts, pickEntries(pts, R.players, rng(`${R.id}-${t}`)));
		let gap = Infinity;
		for (let i = 0; i < e.length; i++) for (let j = 0; j < i; j++) gap = Math.min(gap, Math.hypot(e[i][0] - e[j][0], e[i][1] - e[j][1]));
		const crowded = Math.max(0, 1 - gap / ((0.5 * per) / R.players)) * 3;       // entries much closer than an even share
		const score = (unreachable(stars, e) ? 100 : 0) + unevenness(stars, e) + crowded;
		if (score < best) (best = score), (ents = e);
	}
	const guard = stars.find((s) => s.name === R.guard)?.name ?? null;
	const homes = pickHomes(stars.filter((s) => s.name !== guard), ents, true);
	const guarded = guard ?? pickGuarded(stars, homes);
	const rnd = rng(`${R.id}-clouds`);
	let clouds: MapDisc[] = [];
	for (const nb of nebulae) {
		const c: Pt = [(nb.at[0] - cx) * k, (nb.at[1] - cy) * k];
		clouds.push(...nebulaCloud(rnd, stars, ents, c, Math.max(1.5, nb.r * k), Math.max(2, Math.min(8, Math.round(nb.r * k * 1.5)))));
	}
	if (R.madeUpClouds) clouds = makeClouds(rnd, stars, ents, Math.max(3, Math.round(R.stars / 12)));
	const kept = nebulae.length ? `Clouds lie where real nebulae are (${nebulae.map((n) => n.name).join(', ')}).` : R.madeUpClouds ? 'The clouds are made up: there are no nebulae here.' : '';
	const m = {
		format: 2, id: R.id, name: R.name, author: 'Sun Barons',
		description: `${R.about} ${kept} ${CREDIT[R.credit]}`.replace(/\s+/g, ' ').trim().slice(0, 500),
		max_players: R.players, stars, clouds, entries: ents.map(([x, y]) => ({ x, y })), home_stars: homes, guarded
	};
	writeFileSync(join(OUT, `${R.id}.json`), JSON.stringify(m) + '\n');
	const types = Object.fromEntries(['B', 'F', 'G', 'K', 'M'].map((t) => [t, stars.filter((s) => s.type === t).length]));
	console.log(`${R.id}: ${stars.length} stars (of ${cands.length} candidates), ${clouds.length} cloud discs, unevenness ${best.toFixed(2)}, types ${JSON.stringify(types)}, guarded ${guarded}`);
}

// -- the regions -----------------------------------------------------------------------------------------------

const nearest = async (max: number) => (await hyg()).filter((s) => s.type && s.dist <= max).sort((a, b) => a.dist - b.dist);
const hygCand = (s: Hyg): Cand => ({ name: s.name, type: s.type!, p: topDown(s.g) });
const nebAt = (name: string, ra: number, dec: number, d: number, r: number): Nebula => ({ name, at: topDown(toGal(eq(ra, dec, d))), r });

/** A cluster or group from Gaia: inside the circle, parallax and proper motion in their windows; stars too bright
 *  for good Gaia measures (G < bright) are kept on position alone. */
async function gaiaGroup(o: { ra: number; dec: number; r: number; gMax: number; plx?: [number, number]; pm?: [number, number, number]; prefix: string; bright?: number; dist?: [number, number] }) {
	const conds: string[] = [];
	if (o.plx) conds.push(`parallax BETWEEN ${o.plx[0]} AND ${o.plx[1]}`);
	if (o.pm) conds.push(`pmra BETWEEN ${o.pm[0] - o.pm[2]} AND ${o.pm[0] + o.pm[2]} AND pmdec BETWEEN ${o.pm[1] - o.pm[2]} AND ${o.pm[1] + o.pm[2]}`);
	const where = conds.length ? `(${conds.join(' AND ')})${o.bright !== undefined ? ` OR phot_g_mean_mag < ${o.bright}` : ''}` : '';
	const rows = await gaia(o.ra, o.dec, o.r, o.gMax, where);
	const proj = sky(o.ra, o.dec);
	type Row = { mag: number; ra: number; dec: number; type: string; name?: string };
	const list: Row[] = [];
	for (const s of rows) {
		const brightOk = o.bright !== undefined && s.g < o.bright;
		if (!brightOk) {
			if (o.plx && !(s.plx >= o.plx[0] && s.plx <= o.plx[1])) continue;
			if (o.pm && !(Math.hypot(s.pmra - o.pm[0], s.pmdec - o.pm[1]) <= o.pm[2])) continue;
		}
		list.push({ mag: s.g, ra: s.ra, dec: s.dec, type: typeOfColour(s.bprp) });
	}
	// the brightest stars are missing from Gaia or measured badly: take them from HYG (when the group has some)
	if (o.bright !== undefined) {
		const near = (a: Row | Hyg, ra: number, dec: number) => Math.hypot((a.ra - ra) * Math.cos(dec * D2R), a.dec - dec) < 20 / 3600;
		for (const h of await hyg()) {
			if (!(h.mag < o.bright) || !h.type || Math.hypot((h.ra - o.ra) * Math.cos(o.dec * D2R), h.dec - o.dec) > o.r) continue;
			if (o.dist && !(h.dist >= o.dist[0] && h.dist <= o.dist[1])) continue;
			if (!list.some((x) => near(x, h.ra, h.dec))) list.push({ mag: h.mag, ra: h.ra, dec: h.dec, type: h.type, name: h.name });
		}
		list.sort((a, b) => a.mag - b.mag);
	}
	const out: Cand[] = [];
	let i = 0;
	for (const s of list) {
		i++;
		const name = s.name ?? (s.mag < 9 ? await hygNameNear(s.ra, s.dec) : null) ?? `${o.prefix} ${i}`;
		out.push({ name, type: s.type, p: proj(s.ra, s.dec) });
	}
	return { cands: out, proj };
}
const skyNeb = (proj: (ra: number, dec: number) => Pt, name: string, ra: number, dec: number, r: number): Nebula => ({ name, at: proj(ra, dec), r });

const REGIONS: Region[] = [
	// small: 4 players
	{ id: 'real-sol', name: "Sol's Neighbourhood", players: 4, stars: 55, credit: 'HYG', guard: 'Sol', madeUpClouds: true,
		about: 'The star systems nearest the Sun (within about 20 light-years), seen from above the plane of the Milky Way. White dwarfs and brown dwarfs are left out; the Sun is the guarded star.',
		pick: async () => ({ cands: (await nearest(30)).map(hygCand), nebulae: [] }) },
	{ id: 'real-hyades', name: 'The Hyades', players: 4, stars: 55, credit: 'HYG', madeUpClouds: true,
		about: 'The Hyades, the nearest open star cluster (about 150 light-years away, in Taurus), seen from above the plane of the Milky Way.',
		pick: async () => {
			const c = toGal(eq(66.75, 15.87, 47.5));
			const all = (await hyg()).filter((s) => s.type && Math.hypot(s.g[0] - c[0], s.g[1] - c[1], s.g[2] - c[2]) <= 12 && s.pmra > 50 && s.pmra < 150 && s.pmdec > -70 && s.pmdec < 10);
			return { cands: all.sort((a, b) => a.mag - b.mag).map(hygCand), nebulae: [] };
		} },
	{ id: 'real-pleiades', name: 'The Pleiades', players: 4, stars: 55, credit: 'Gaia', guard: 'Alcyone',
		about: 'The Pleiades (the Seven Sisters), an open cluster about 440 light-years away, as seen in the sky: its brightest members.',
		pick: async () => {
			const { cands, proj } = await gaiaGroup({ ra: 56.75, dec: 24.12, r: 2.5, gMax: 14, plx: [6.6, 8.1], pm: [20, -45.5, 5], prefix: 'Pleiad', bright: 4.5, dist: [100, 180] });
			return { cands, nebulae: [skyNeb(proj, 'the Merope Nebula', 56.58, 23.9, 0.35), skyNeb(proj, 'the Maia Nebula', 56.46, 24.4, 0.2)] };
		} },
	// medium: 6 players
	{ id: 'real-beehive', name: 'The Beehive', players: 6, stars: 100, credit: 'Gaia', madeUpClouds: true,
		about: 'The Beehive (Praesepe), an open cluster in Cancer about 600 light-years away, as seen in the sky: its brightest members.',
		pick: async () => ({ cands: (await gaiaGroup({ ra: 130.1, dec: 19.67, r: 2.5, gMax: 15, plx: [4.9, 5.9], pm: [-36, -12.9, 4], prefix: 'Praesepe' })).cands, nebulae: [] }) },
	{ id: 'real-alpha-persei', name: 'The Alpha Persei Cluster', players: 6, stars: 100, credit: 'Gaia', guard: 'Mirfak', madeUpClouds: true,
		about: 'The Alpha Persei cluster around Mirfak, about 570 light-years away, as seen in the sky: its brightest members.',
		pick: async () => ({ cands: (await gaiaGroup({ ra: 52.5, dec: 49.0, r: 4, gMax: 14, plx: [5.2, 6.4], pm: [23, -25.5, 5], prefix: 'Per OB3', bright: 3.5, dist: [120, 250] })).cands, nebulae: [] }) },
	{ id: 'real-orion', name: "Orion's Belt and Sword", players: 6, stars: 100, credit: 'Gaia', guard: 'Alnilam',
		about: "The young stars of Orion's Belt and Sword, about 1,300 light-years away, as seen in the sky.",
		pick: async () => {
			const { cands, proj } = await gaiaGroup({ ra: 84.3, dec: -3.6, r: 4.2, gMax: 11.5, plx: [2.2, 3.3], prefix: 'Ori', bright: 4, dist: [200, 1000] });
			return { cands, nebulae: [skyNeb(proj, 'the Orion Nebula', 83.82, -5.39, 0.4), skyNeb(proj, 'the Running Man Nebula', 83.85, -4.85, 0.2),
				skyNeb(proj, 'the Horsehead Nebula', 85.25, -2.46, 0.25), skyNeb(proj, 'the Flame Nebula', 85.42, -1.9, 0.2), skyNeb(proj, 'M78', 86.69, 0.08, 0.2)] };
		} },
	// large: 8 players
	{ id: 'real-forty', name: 'Forty Light-Years', players: 8, stars: 170, credit: 'HYG', guard: 'Sol', madeUpClouds: true,
		about: 'The 170 star systems nearest the Sun (out to about 40 light-years), seen from above the plane of the Milky Way. White dwarfs and brown dwarfs are left out; the Sun is the guarded star.',
		pick: async () => ({ cands: (await nearest(30)).map(hygCand), nebulae: [] }) },
	{ id: 'real-scorpius', name: 'Antares and Rho Ophiuchi', players: 8, stars: 170, credit: 'Gaia', guard: 'Antares',
		about: 'Upper Scorpius, the young star group around Antares and Rho Ophiuchi, about 470 light-years away, as seen in the sky.',
		pick: async () => {
			const { cands, proj } = await gaiaGroup({ ra: 244.5, dec: -23.5, r: 7, gMax: 12, plx: [5.6, 8.8], pm: [-11, -23, 8], prefix: 'USco', bright: 3.5, dist: [90, 220] });
			return { cands, nebulae: [skyNeb(proj, 'the Rho Ophiuchi clouds', 246.8, -24.5, 1.2), skyNeb(proj, 'the Blue Horsehead', 242.3, -19.5, 1.0), skyNeb(proj, 'the Antares Nebula', 247.4, -26.4, 0.5)] };
		} },
	{ id: 'real-omega-centauri', name: 'Omega Centauri', players: 8, stars: 170, credit: 'Gaia', madeUpClouds: true,
		about: 'Omega Centauri, the largest globular cluster of the Milky Way (about 17,000 light-years away), as seen in the sky: the brightest of its ten million stars, old red giants among them.',
		pick: async () => ({ cands: (await gaiaGroup({ ra: 201.697, dec: -47.479, r: 0.45, gMax: 14, plx: [-1, 0.6], pm: [-3.25, -6.75, 1.5], prefix: 'OCen' })).cands, nebulae: [] }) },
	// very large: 10 players
	{ id: 'real-orion-arm', name: 'The Orion Arm', players: 10, stars: 260, credit: 'HYG', guard: 'Sol',
		about: "A stretch of the Milky Way's Orion Arm, some 1,600 light-years across around the Sun, seen from above the plane of the galaxy: its most luminous stars, and the Sun (the guarded star).",
		pick: async () => {
			const all = (await hyg()).filter((s) => s.type && s.dist <= 500 && Math.abs(s.g[2]) < 150 && s.absmag < -1.2).sort((a, b) => a.absmag - b.absmag);
			const sol = (await hyg()).find((s) => s.name === 'Sol')!;
			return { cands: [hygCand(sol), ...all.map(hygCand)], nebulae: [nebAt('the Orion Nebula', 83.82, -5.39, 412, 25), nebAt('the Taurus clouds', 68, 26, 140, 20), nebAt('the Rho Ophiuchi clouds', 246.8, -24.5, 137, 15),
				nebAt('the Coalsack', 190.5, -62.5, 180, 15), nebAt('the Lupus clouds', 240, -37, 155, 15), nebAt('the Chamaeleon clouds', 167, -77, 190, 15), nebAt('the Perseus clouds', 52.3, 31.3, 300, 20), nebAt('the California Nebula', 60.2, 36.4, 450, 20)] };
		} },
	{ id: 'real-47-tucanae', name: '47 Tucanae', players: 10, stars: 260, credit: 'Gaia', madeUpClouds: true,
		about: '47 Tucanae, a bright globular cluster about 15,000 light-years away, as seen in the sky: the brightest of its million stars.',
		pick: async () => ({ cands: (await gaiaGroup({ ra: 6.024, dec: -72.081, r: 0.2, gMax: 14, plx: [-1, 0.6], pm: [5.25, -2.53, 1.5], prefix: '47 Tuc' })).cands, nebulae: [] }) },
	{ id: 'real-lmc', name: 'The Large Magellanic Cloud', players: 10, stars: 260, credit: 'Gaia',
		about: 'The Large Magellanic Cloud, a small galaxy next to ours about 160,000 light-years away, as seen in the sky: its brightest stars, supergiants all.',
		pick: async () => {
			const { cands, proj } = await gaiaGroup({ ra: 81.5, dec: -69.0, r: 4.5, gMax: 13, plx: [-0.5, 0.2], pm: [1.85, 0.3, 0.8], prefix: 'LMC' });
			return { cands, nebulae: [skyNeb(proj, 'the Tarantula Nebula', 84.67, -69.1, 0.6), skyNeb(proj, 'N11', 74.2, -66.4, 0.4), skyNeb(proj, 'N44', 80.6, -67.95, 0.3), skyNeb(proj, 'N159', 85.0, -69.75, 0.3)] };
		} }
];

const want = process.argv.slice(2);
for (const R of REGIONS) if (!want.length || want.includes(R.id)) await build(R);
