import { ORIGIN } from '#lib/site.ts';

export const prerender = true;
export const GET = () => new Response(`User-agent: *\nDisallow: /api/\nDisallow: /engine/\n\nSitemap: ${ORIGIN}/sitemap.xml\n`, { headers: { 'content-type': 'text/plain' } });
