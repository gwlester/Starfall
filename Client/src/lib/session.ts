// The session token (no cookies: many people block them). Sent as "Authorization: Bearer <token>". Kept in
// localStorage when the browser allows it; when site storage is blocked too, it can arrive in the URL fragment
// (#auth=...), which browsers never send to the server. Same rules as the old pages' session.js.

const KEY = 'sfToken';
let mem: string | null = null;

function storage(): Storage | null {
	try {
		const k = '__sf';
		localStorage.setItem(k, k);
		localStorage.removeItem(k);
		return localStorage;
	} catch {
		return null;
	}
}
const store = typeof window === 'undefined' ? null : storage();

/** Take a token handed over in the URL fragment (from the old pages) and remove it from the address bar. */
export function takeFromHash(): void {
	if (typeof location === 'undefined') return;
	const m = /(?:^#|&)auth=([A-Za-z0-9_-]+)/.exec(location.hash);
	if (!m) return;
	setToken(m[1]);
	const rest = location.hash.slice(1).split('&').filter((p) => p && !p.startsWith('auth=')).join('&');
	history.replaceState(history.state, '', location.pathname + location.search + (rest ? '#' + rest : ''));
}

export const token = (): string | null => mem || store?.getItem(KEY) || null;
export const storageOk = (): boolean => store !== null;

export function setToken(t: string | null): void {
	mem = t;
	if (!store) return;
	if (t) store.setItem(KEY, t);
	else store.removeItem(KEY);
}

/** A small saved preference (theme, dev user, closed panels...). */
export function pref(k: string): string | null;
export function pref(k: string, v: string | null): void;
export function pref(k: string, v?: string | null): string | null | void {
	if (v === undefined) return store?.getItem(k) ?? null;
	if (!store) return;
	if (v === null) store.removeItem(k);
	else store.setItem(k, v);
}

/** A link to one of the old pages that keeps the session when storage is blocked. */
export function oldLink(url: string): string {
	const t = token();
	if (storageOk() || !t) return url;
	return url + (url.includes('#') ? '&' : '#') + 'auth=' + t;
}
