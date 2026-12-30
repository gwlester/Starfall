import { error } from '@sveltejs/kit';
import { GUIDES, guide } from '#lib/help/guides.ts';

export const ssr = true;
export const prerender = true;
export const entries = () => GUIDES.map((g) => ({ guide: g.slug }));
export function load({ params }: { params: { guide: string } }) {
	const g = guide(params.guide);
	if (!g) error(404, 'There is no such page.');
	return { g };
}
