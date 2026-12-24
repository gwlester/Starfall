import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// The modules that need a browser (storage, the address bar, Cognito's pages), with small stand-ins for it.
const jwt = (exp: number) => `h.${btoa(JSON.stringify({ exp }))}.s`;
const inAnHour = () => Date.now() / 1000 + 3600;
let store: Map<string, string>, blocked: boolean, went: string[], asked: { url: string; body: string; headers: Record<string, string> }[];
let answer: (url: string) => { ok: boolean; json: () => Promise<unknown> } | Promise<never>;

function address(url: string) {
	const u = new URL(url);
	vi.stubGlobal('location', { origin: u.origin, pathname: u.pathname, search: u.search, hash: u.hash, assign: (x: string) => went.push(x) });
}
beforeEach(() => {
	store = new Map();
	blocked = false;
	went = [];
	asked = [];
	answer = () => ({ ok: true, json: async () => ({}) });
	vi.resetModules();
	vi.stubGlobal('window', {});
	vi.stubGlobal('localStorage', {
		getItem: (k: string) => store.get(k) ?? null,
		setItem: (k: string, v: string) => { if (blocked) throw new Error('blocked'); store.set(k, v); },
		removeItem: (k: string) => store.delete(k)
	});
	vi.stubGlobal('history', { state: null, replaceState: (_s: unknown, _t: string, url: string) => went.push(url) });
	vi.stubGlobal('fetch', async (url: string, o: { body: unknown; headers: Record<string, string> }) => {
		asked.push({ url, body: String(o?.body), headers: o?.headers });
		return answer(url);
	});
	address('https://s.example/maps?x=1');
});
afterEach(() => void vi.unstubAllGlobals());

describe('the session', () => {
	it('is kept in the browser until signed out', async () => {
		const s = await import('./session.ts');
		expect(s.storageOk()).toBe(true);
		s.setToken('abc');
		expect(store.get('sfToken')).toBe('abc');
		expect(s.token()).toBe('abc');
		s.setToken(null);
		expect(s.token()).toBeNull();
		s.pref('look', 'retro');
		expect(s.pref('look')).toBe('retro');
		s.pref('look', null);
		expect(s.pref('look')).toBeNull();
	});
	it('works for one visit when the browser blocks storage', async () => {
		blocked = true;
		const s = await import('./session.ts');
		expect(s.storageOk()).toBe(false);
		s.setToken('abc');
		s.pref('look', 'retro');
		expect(s.token()).toBe('abc');
		expect(s.pref('look')).toBeNull();
	});
	it('takes a token from the address and removes it there', async () => {
		const s = await import('./session.ts');
		s.takeFromHash();
		expect(went).toEqual([]);
		address('https://s.example/play?x=1#tab=chat&auth=tok_1');
		s.takeFromHash();
		expect(s.token()).toBe('tok_1');
		address('https://s.example/play#auth=tok_2');
		s.takeFromHash();
		expect(went).toEqual(['/play?x=1#tab=chat', '/play']);
		vi.stubGlobal('location', undefined);
		s.takeFromHash();
		expect(s.token()).toBe('tok_2');
	});
});

describe('calls to the server', () => {
	it('say when the session is gone or a subscription is needed', async () => {
		const a = await import('./api.ts');
		answer = () => ({ ok: true, status: 401, json: async () => ({ error: 'sign in first' }) }) as never;
		expect((await a.api('/api/games')).error).toBe('sign in first');             // nobody listens yet
		const seen: string[] = [];
		a.whenSignedOut(() => seen.push('out'));
		a.whenSubscriptionNeeded((why) => seen.push(why));
		await a.api('/api/signin', {});                                               // a wrong password is not a lost session
		await a.api('/api/games');
		answer = () => ({ ok: true, status: 200, json: async () => ({ errors: ['needs a subscription'], subscription: true }) }) as never;
		await a.api('/api/games', {});
		expect(seen).toEqual(['out', 'needs a subscription']);
	});
	it('explain a server that cannot be reached or talks nonsense', async () => {
		const a = await import('./api.ts');
		answer = () => Promise.reject(new Error('offline'));
		await expect(a.api('/api/me')).rejects.toThrow('cannot be reached');
		answer = () => ({ ok: false, status: 502, json: async () => { throw new Error('html'); } }) as never;
		await expect(a.api('/api/me')).rejects.toThrow('The server answered 502');
		expect(a.errorText({ errors: ['a', 'b'] })).toBe('a; b');
		expect(a.errorText({ error: 'c' })).toBe('c');
		expect(a.errorText(null)).toBe('Something went wrong.');
	});
	it('act as a test user and in the background when asked', async () => {
		const a = await import('./api.ts');
		(await import('./session.ts')).setToken('tok');
		a.setDevUser('player1');
		expect(a.getDevUser()).toBe('player1');
		expect(a.headers(true)).toMatchObject({ Authorization: 'Bearer tok', 'X-Dev-User': 'player1', 'X-Background': '1' });
	});
});

const CONF = { region: 'us-east-1', pool_id: 'p', client_id: 'cid', domain: 'login.example' };
describe('signing in through Cognito', () => {
	const load = async () => {
		const c = await import('./cognito.ts'), s = await import('./session.ts');
		c.useCognito(CONF);
		return { c, s };
	};
	it('does nothing on a server without Cognito', async () => {
		const c = await import('./cognito.ts');
		expect(c.cognitoOn()).toBe(false);
		await c.signIn();
		c.signOut();
		await c.fresh();
		expect([went, asked]).toEqual([[], []]);
	});
	it('goes to the sign-in pages and comes back with tokens and the guest', async () => {
		const { c, s } = await load();
		expect(c.cognitoOn()).toBe(true);
		s.setToken('guest-token');
		await c.signIn({ signup: true });
		const to = new URL(went[0]), state = to.searchParams.get('state')!;
		expect(to.origin + to.pathname).toBe('https://login.example/signup');
		expect(to.searchParams.get('redirect_uri')).toBe('https://s.example/auth/callback');
		expect(to.searchParams.get('code_challenge')).toBe(await c.challenge(store.get('sfPkce')!));
		answer = () => ({ ok: true, json: async () => ({ id_token: jwt(inAnHour()), access_token: 'acc', refresh_token: 'ref' }) });
		expect(await c.finishSignIn(new URLSearchParams({ code: 'c', state }))).toEqual({ back: '/maps?x=1', guest: 'guest-token' });
		expect(asked[0].body).toContain('grant_type=authorization_code');
		expect(store.get('sfRefresh')).toBe('ref');
		expect(store.has('sfPkce')).toBe(false);
	});
	it('can ask for the password again and never returns to the callback page', async () => {
		const { c } = await load();
		await c.signIn({ again: true, back: '/auth/callback' });
		expect(new URL(went[0]).searchParams.get('prompt')).toBe('login');
		expect(went[0]).toContain('/oauth2/authorize?');
		answer = () => ({ ok: true, json: async () => ({ id_token: jwt(inAnHour()), access_token: 'a' }) });
		expect((await c.finishSignIn(new URLSearchParams({ code: 'c', state: store.get('sfState')! }))).back).toBe('/');
	});
	it('refuses answers that are not for this tab', async () => {
		const { c } = await load();
		expect((await c.finishSignIn(new URLSearchParams({ error: 'denied' }))).error).toBe('denied');
		expect((await c.finishSignIn(new URLSearchParams({ error: 'x', error_description: 'You said no' }))).error).toBe('You said no');
		expect((await c.finishSignIn(new URLSearchParams({ code: 'c', state: 'forged' }))).error).toContain('did not match');
		await c.signIn();
		expect((await c.finishSignIn(new URLSearchParams({ code: 'c', state: 'forged' }))).error).toContain('did not match');
		answer = () => ({ ok: false, json: async () => ({}) });
		expect((await c.finishSignIn(new URLSearchParams({ code: 'c', state: store.get('sfState')! }))).error).toContain('Signing in failed');
	});
	it('gets a new token once, just before the old one runs out', async () => {
		const { c, s } = await load();
		s.setToken(jwt(inAnHour()));
		await c.fresh();
		s.setToken(jwt(Date.now() / 1000 + 5));
		await c.fresh();                                                             // no refresh token to use
		expect(asked).toEqual([]);
		s.pref('sfRefresh', 'ref');
		const next = jwt(inAnHour());
		answer = () => ({ ok: true, json: async () => ({ id_token: next, access_token: 'acc2' }) });
		await Promise.all([c.fresh(), c.fresh()]);
		expect(asked.length).toBe(1);
		expect(s.token()).toBe(next);
		s.setToken(jwt(1));
		answer = () => Promise.reject(new Error('offline'));
		await c.fresh();
		expect(s.token()).toBeNull();                                                // revoked or too old: signed out
	});
	it('signs out here and at Cognito', async () => {
		const { c, s } = await load();
		s.setToken(jwt(inAnHour()));
		s.pref('sfRefresh', 'ref');
		answer = () => Promise.reject(new Error('offline'));
		c.signOut();
		expect(s.token()).toBeNull();
		expect(asked[0].url).toBe('https://login.example/oauth2/revoke');
		expect(went[0]).toContain('https://login.example/logout?client_id=cid');
	});
	it("uses Cognito's user API and passes on its refusals", async () => {
		const { c, s } = await load();
		s.pref('sfAccess', 'acc');
		answer = () => ({ ok: true, json: async () => ({ Credentials: [] }) });
		expect(await c.idp('ListWebAuthnCredentials', { MaxResults: 5 })).toEqual({ Credentials: [] });
		expect(asked[0].headers['X-Amz-Target']).toBe('AWSCognitoIdentityProviderService.ListWebAuthnCredentials');
		expect(JSON.parse(asked[0].body)).toEqual({ AccessToken: 'acc', MaxResults: 5 });
		answer = () => ({ ok: false, json: async () => ({ __type: 'InvalidPasswordException', message: 'too short' }) });
		await expect(c.idp('ChangePassword')).rejects.toThrow('not strong enough: too short');
		answer = () => ({ ok: false, json: async () => { throw new Error('no json'); } });
		await expect(c.idp('ChangePassword')).rejects.toThrow('Cognito refused');
		expect(c.idpError({ __type: 'TooManyRequestsException' })).toContain('wait');
		expect(c.idpError({ __type: 'InvalidPasswordException' })).toContain('not strong enough');
		expect(c.idpError({ __type: 'OddException' })).toBe('OddException');
	});
});
