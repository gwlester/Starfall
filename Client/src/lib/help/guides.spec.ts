import { describe, expect, it } from 'vitest';
import addresses from '../addresses.json' with { type: 'json' };
import { GUIDES, guide, topicsOf } from './guides.ts';

describe('the public "How to play" pages', () => {
	it('are the addresses the servers know', () => {
		expect(GUIDES.map((g) => g.slug)).toEqual(addresses.guides);
		const routes = Object.keys(import.meta.glob('/src/routes/**/+page.svelte')).map((p) => p.split('/')[3]).filter((p) => p !== '+page.svelte' && p !== 'how-to-play');
		expect([...new Set(routes)].sort()).toEqual(addresses.app);
	});
	it('show topics once, and none about running the site', () => {
		const all = GUIDES.flatMap(topicsOf);
		expect(new Set(all.map((t) => t.id)).size).toBe(all.length);
		for (const t of all) {
			expect(['anyone', 'join', 'creator']).toContain(t.need);
			expect(t.body).not.toMatch(/\{[a-z]+\}/);          // nothing left to fill in
		}
		expect(guide('admin')).toBeUndefined();
	});
	it('have descriptions of a length search engines show', () => {
		for (const g of GUIDES) expect(g.description.length, g.slug).toBeLessThan(155);
	});
});
