// Calls to the server's JSON API (housekeeping: accounts, the lobby, chat), and to the game engine during play.
import { token } from './session';
import { fresh } from './cognito';

/** A JSON reply. The API is untyped JSON; pages read the fields they know. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Json = any;

let devUser = '';
/** Dev server only: act as a test user (X-Dev-User header). */
export const setDevUser = (u: string) => (devUser = u);
export const getDevUser = () => devUser;

export function headers(background = false): Record<string, string> {
	const h: Record<string, string> = { 'Content-Type': 'application/json' };
	const t = token();
	if (t) h.Authorization = 'Bearer ' + t;
	if (devUser) h['X-Dev-User'] = devUser;
	if (background) h['X-Background'] = '1'; // looking does not keep a session alive
	return h;
}

export class ApiError extends Error {}

let onSignedOut: () => void = () => {};
/** Called when the server says the session is gone (401): the app shows the sign-in page. */
export const whenSignedOut = (f: () => void) => (onSignedOut = f);

let onSubscription: (why: string) => void = () => {};
/** Called when the server refuses something a subscription would allow: the app shows the "subscription needed" popup. */
export const whenSubscriptionNeeded = (f: (why: string) => void) => (onSubscription = f);

/** GET when `body` is undefined, else POST it as JSON. Network failures throw ApiError; API errors come back as JSON. */
export async function api(path: string, body?: unknown, opts: { background?: boolean } = {}): Promise<Json> {
	let r: Response;
	try {
		await fresh(); // AWS: a new ID token before this one runs out
		r = await fetch(path, body === undefined
			? { headers: headers(opts.background) }
			: { method: 'POST', headers: headers(opts.background), body: JSON.stringify(body) });
	} catch (e) {
		throw new ApiError('The server cannot be reached. Check your connection.');
	}
	if (r.status === 401 && !path.startsWith('/api/sign')) onSignedOut();
	try {
		const j = await r.json();
		if (j?.subscription) onSubscription(errorText(j)); // AWS: a subscription would allow it (ToDo 7)
		return j;
	} catch {
		throw new ApiError(`The server answered ${r.status} without data.`);
	}
}

/** A call to the game engine, during play: `pass` (from housekeeping) says whose seat it is. Our server hands /engine/ on to it. The
 *  engine's refusals come back as {error, status}; a pass that has run out or been replaced has status 401 or 403. */
export async function engine(path: string, pass: string, body?: unknown): Promise<Json> {
	let r: Response, j: Json;
	try {
		r = await fetch('/engine' + path, {
			headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + pass },
			...(body === undefined ? {} : { method: 'POST', body: JSON.stringify(body) })
		});
		j = await r.json();
	} catch {
		throw new ApiError('The server cannot be reached. Check your connection.');
	}
	if (r.status >= 500) throw new ApiError('The game engine cannot be reached just now. Try again in a moment.');
	return r.ok ? j : { status: r.status, error: j.problems?.join('; ') || j.error || `The server answered ${r.status}.` };
}

/** The error text of a failed reply ({errors: [...]} or {error: "..."}). */
export const errorText = (r: Json): string => (r?.errors ? r.errors.join('; ') : r?.error || 'Something went wrong.');
