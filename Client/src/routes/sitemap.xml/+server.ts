import { GUIDES } from '#lib/help/guides.ts';
import { ORIGIN } from '#lib/site.ts';

export const prerender = true;
export function GET() {
	const at = ['/', '/how-to-play', ...GUIDES.map((g) => `/how-to-play/${g.slug}`)];
	return new Response(`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${at.map((p) => `<url><loc>${ORIGIN}${p}</loc></url>`).join('\n')}\n</urlset>\n`, { headers: { 'content-type': 'application/xml' } });
}
