// The signed-in user, the dev-server test users and the look (art set), shared by every page.
import { api, setDevUser, whenSignedOut, type Json } from './api';
import { pref, setToken, takeFromHash } from './session';
import { ART_SETS } from './art/sets.js';
import { themeArt } from './art/theme.ts';

export type ArtSet = (typeof ART_SETS)[number];

class AppState {
	me = $state<Json | null>(null);
	loaded = $state(false);
	sessionMinutes = $state(15);
	devUsers = $state<string[]>([]);
	dev = $state('');
	expired = $state(false);
	/** The look: the game creator's choice for that game, unless the player picked one for their own screen (R40-6). */
	artId = $state<string>(pref('art') || '');
	gameArtId = $state<string | null>(null);
	/** Creators' themes in use, as art sets, by id ("theme:<id>"). */
	themes = $state<Record<string, Json>>({});
	addTheme(t: Json): void {
		this.themes[`theme:${t.id}`] = themeArt(t);
	}
	/** Text size (R40-7): "1" normal, "1.2" large. This device only. */
	scale = $state(pref('textScale') || '1');
	setScale(v: string): void {
		this.scale = v;
		pref('textScale', v === '1' ? null : v);
	}

	get art(): ArtSet {
		const want = this.artId || this.gameArtId || 'minimal';
		if (want.startsWith('theme:')) return (this.themes[want] as ArtSet) || ART_SETS[0];
		return ART_SETS.find((a) => a.id === want) || ART_SETS[0];
	}
	can(role: string): boolean {
		return !!this.me && (this.me.roles || []).includes(role);
	}
	/** Someone trying the tutorial without an account: they may do the lessons and nothing else. */
	get guest(): boolean {
		return !!this.me?.guest;
	}
	/** The roles help is shown for: a guest reads help on playing, like a new player. */
	get helpRoles(): string[] | null {
		return this.me ? (this.guest ? ['join'] : this.me.roles || []) : null;
	}
	/** Become a guest (no account) and go to the lessons. Returns an error text, or ''. */
	async startGuest(): Promise<string> {
		const r = await api('/api/guest', {});
		if (!r.ok) return (r.errors || [r.error || 'could not start']).join('; ');
		setToken(r.token);
		this.expired = false;
		await this.load();
		return '';
	}

	async load(): Promise<void> {
		takeFromHash();
		this.devUsers = (await api('/api/dev/users')).users || [];
		const d = pref('devUser') || '';
		this.dev = this.devUsers.includes(d) ? d : '';
		setDevUser(this.dev);
		const r = await api('/api/me');
		this.me = r.user || null;
		this.sessionMinutes = r.session_minutes || 15;
		if (!this.me) setToken(null);
		this.loaded = true;
	}
	async setDev(u: string): Promise<void> {
		pref('devUser', u || null);
		await this.load();
	}
	/** '' = no choice of my own: use the game's (or the default). */
	setArt(id: string): void {
		this.artId = id;
		pref('art', id || null);
	}
	async signOut(): Promise<void> {
		await api('/api/signout', {});
		setToken(null);
		this.me = null;
	}
}

export const app = new AppState();
whenSignedOut(() => {
	if (app.me) app.expired = true;
	app.me = null;
	setToken(null);
});
