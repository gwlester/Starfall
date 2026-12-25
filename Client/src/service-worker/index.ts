// The installable app (R40-10): the client's files are kept on the device so it opens without a connection.
// Game data (/api, /engine) always goes to the server and is never stored here: views are secret per player.
import { assets, immutable } from '$app/manifest';
import { version } from '$app/env';

const sw = self as unknown as ServiceWorkerGlobalScope;
const CACHE = `starfall-${version}`;
const BASE = new URL(sw.registration.scope).pathname.replace(/\/$/, ''); // '' when served at the root
const PAGE = `${BASE}/200.html`; // the single-page app's page, for every client-side route
const at = (p: string) => `${BASE}/${p.replace(/^\//, '')}`;
const ASSETS = [...immutable.map((x) => at(x.path)), ...assets.map((x) => at(x.path)), PAGE];

sw.addEventListener('install', (event) => {
	event.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => sw.skipWaiting()));
});

sw.addEventListener('activate', (event) => {
	event.waitUntil(
		caches.keys()
			.then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
			.then(() => sw.clients.claim())
	);
});

sw.addEventListener('fetch', (event) => {
	const req = event.request;
	if (req.method !== 'GET') return;
	const url = new URL(req.url);
	if (url.origin !== sw.location.origin || url.pathname.startsWith('/api/') || url.pathname.startsWith('/engine/')) return;

	event.respondWith((async () => {
		const cache = await caches.open(CACHE);
		if (ASSETS.includes(url.pathname)) {
			const hit = await cache.match(url.pathname);
			if (hit) return hit;
		}
		try {
			return await fetch(req);
		} catch (e) {
			// offline: pages fall back to the app's page; anything else we may have kept
			if (req.mode === 'navigate') {
				const page = await cache.match(PAGE);
				if (page) return page;
			}
			const hit = await cache.match(req);
			if (hit) return hit;
			throw e;
		}
	})());
});
