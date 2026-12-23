// On AWS (ToDo 6) people sign in on Cognito's managed login pages (password, passkey, Google, Facebook), not here.
// The browser does the OAuth "authorization code with PKCE" flow itself: no secret, nothing for the server to store.
// The ID token goes to the API as the Bearer token; the refresh token gets a new one when it runs out (1 hour).
// Password changes and passkeys go straight to Cognito with the access token.
import { pref, setToken, token } from './session';

export type CognitoConf = { region: string; pool_id: string; client_id: string; domain: string };

let conf: CognitoConf | null = null;
/** Called once /api/me says we are on AWS. */
export const useCognito = (c: CognitoConf | null) => (conf = c);
export const cognitoOn = (): boolean => conf !== null;

const K = { verifier: 'sfPkce', state: 'sfState', back: 'sfBack', refresh: 'sfRefresh', access: 'sfAccess', guest: 'sfGuest' };
const callback = () => location.origin + '/auth/callback';
const rand = (n: number) => b64url(crypto.getRandomValues(new Uint8Array(n)));

export function b64url(b: Uint8Array | ArrayBuffer): string {
	const u = b instanceof Uint8Array ? b : new Uint8Array(b);
	let s = '';
	for (const x of u) s += String.fromCharCode(x);
	return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

/** The PKCE challenge for a verifier: base64url(SHA-256(verifier)). */
export async function challenge(verifier: string): Promise<string> {
	return b64url(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier)));
}

/** The seconds-since-1970 a JWT runs out at (0 if it is not one). */
export function expiresAt(jwt: string | null): number {
	try {
		const p = JSON.parse(atob(jwt!.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
		return Number(p.exp) || 0;
	} catch {
		return 0;
	}
}

/** Go to the sign-in pages. `signup` opens the "create an account" page; `again` makes Cognito ask even if it
 * remembers the person (for deleting the account). A guest's token is kept so their lessons come along. */
export async function signIn(opts: { signup?: boolean; again?: boolean; back?: string } = {}): Promise<void> {
	if (!conf) return;
	const verifier = rand(48), state = rand(16);
	pref(K.verifier, verifier);
	pref(K.state, state);
	pref(K.back, opts.back || location.pathname + location.search);
	const guest = token();
	if (guest && !guest.includes('.')) pref(K.guest, guest);             // a guest's token, not a Cognito JWT
	const q = new URLSearchParams({ response_type: 'code', client_id: conf.client_id, redirect_uri: callback(),
		scope: 'openid email profile aws.cognito.signin.user.admin', state,
		code_challenge_method: 'S256', code_challenge: await challenge(verifier) });
	if (opts.again) q.set('prompt', 'login');
	location.assign(`https://${conf.domain}/${opts.signup ? 'signup' : 'oauth2/authorize'}?${q}`);
}

async function tokenCall(body: Record<string, string>): Promise<Record<string, string> | null> {
	const r = await fetch(`https://${conf!.domain}/oauth2/token`, {
		method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
		body: new URLSearchParams({ client_id: conf!.client_id, ...body }) });
	return r.ok ? r.json() : null;
}

function keep(t: Record<string, string>): void {
	setToken(t.id_token);
	pref(K.access, t.access_token);
	if (t.refresh_token) pref(K.refresh, t.refresh_token);
}

/** Back from the sign-in pages: trade the code for tokens. Returns where to go next, or an error text. */
export async function finishSignIn(params: URLSearchParams): Promise<{ back?: string; guest?: string; error?: string }> {
	if (params.get('error')) return { error: params.get('error_description') || params.get('error')! };
	const code = params.get('code'), state = params.get('state'), verifier = pref(K.verifier);
	if (!code || !verifier || state !== pref(K.state)) return { error: 'The sign-in did not match this browser tab. Please try again.' };
	pref(K.verifier, null);
	pref(K.state, null);
	const t = await tokenCall({ grant_type: 'authorization_code', code, redirect_uri: callback(), code_verifier: verifier });
	if (!t) return { error: 'Signing in failed. Please try again.' };
	keep(t);
	const guest = pref(K.guest) || undefined;
	pref(K.guest, null);
	const back = pref(K.back) || '/';
	pref(K.back, null);
	return { back: back.startsWith('/auth/') ? '/' : back, guest };
}

let refreshing: Promise<void> | null = null;
/** Before each API call: a new ID token if this one runs out within a minute. No refresh token: nothing to do. */
export function fresh(): Promise<void> {
	if (!conf) return Promise.resolve();
	const t = token();
	if (!t || !t.includes('.') || expiresAt(t) - Date.now() / 1000 > 60) return Promise.resolve();
	const rt = pref(K.refresh);
	if (!rt) return Promise.resolve();
	return (refreshing ||= (async () => {
		const n = await tokenCall({ grant_type: 'refresh_token', refresh_token: rt }).catch(() => null);
		if (n) keep(n);
		else forget();                                                      // refresh token gone (30 days, or revoked)
		refreshing = null;
	})());
}

function forget(): void {
	setToken(null);
	pref(K.refresh, null);
	pref(K.access, null);
}

/** Sign out here and at Cognito (so the next person on this browser is not signed straight back in). */
export function signOut(): void {
	if (!conf) return;
	const rt = pref(K.refresh);
	if (rt) void fetch(`https://${conf.domain}/oauth2/revoke`, { method: 'POST', keepalive: true,
		headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
		body: new URLSearchParams({ client_id: conf.client_id, token: rt }) }).catch(() => {});
	forget();
	location.assign(`https://${conf.domain}/logout?` + new URLSearchParams({ client_id: conf.client_id, logout_uri: location.origin + '/' }));
}

// --- Cognito's user API, called with the access token ---------------------------------------------------------
type J = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

/** One call to Cognito's user API. Throws an Error with Cognito's message when it refuses. */
export async function idp(action: string, body: J = {}): Promise<J> {
	await fresh();
	const r = await fetch(`https://cognito-idp.${conf!.region}.amazonaws.com/`, {
		method: 'POST', headers: { 'Content-Type': 'application/x-amz-json-1.1', 'X-Amz-Target': `AWSCognitoIdentityProviderService.${action}` },
		body: JSON.stringify({ AccessToken: pref(K.access), ...body }) });
	const out = await r.json().catch(() => ({}));
	if (!r.ok) throw new Error(idpError(out));
	return out;
}

/** Cognito's refusal in plain words. */
export function idpError(out: J): string {
	const type = String(out.__type || '').split('#').pop();
	if (type === 'NotAuthorizedException') return 'the current password is wrong';
	if (type === 'InvalidPasswordException') return 'the new password is not strong enough: ' + (out.message || '');
	if (type === 'LimitExceededException' || type === 'TooManyRequestsException') return 'too many tries; wait a few minutes';
	return out.message || type || 'Cognito refused';
}
