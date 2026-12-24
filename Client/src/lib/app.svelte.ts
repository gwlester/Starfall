// The signed-in user, the dev-server test users and the look (art set), shared by every page.
import { api, setDevUser, whenSignedOut, whenSubscriptionNeeded, type Json } from './api';
import { pref, setToken, takeFromHash } from './session';
import { ART_SETS } from './art/sets.js';
import { themeArt } from './art/theme.ts';
import * as cognito from './cognito';

export type ArtSet = (typeof ART_SETS)[number];

class AppState {
	me = $state<Json | null>(null);
	loaded = $state(false);
	sessionMinutes = $state(15);
	devUsers = $state<string[]>([]);
	dev = $state('');
	expired = $state(false);
	/** Why a subscription is needed, for the popup ('' = no popup). */
	needSub = $state('');
	/** Where this runs: "local" (our own sign-in pages) or "aws" (Cognito's managed login, subscriptions). */
	cloud = $state<Json>({ mode: 'local' });
	/** What this player may do without a subscription (AWS), from /api/me. */
	plan = $state<Json | null>(null);
	/** AWS: they must agree to the terms of service before anything else. */
	needTerms = $state(false);
	/** Goes up when a message is read or an announcement dismissed at the top of a page, so that the Messages page follows. */
	noticesRead = $state(0);
	/** Took or left a seat: ask again which real-time games I wait in (components/Waiting.svelte). */
	joined = $state(0);
	/** Something changed in a real-time game I wait in: the lists and the game's details load again. */
	waitChanged = $state(0);
	/** A real-time game of mine that has just started and is not opened yet: its name, for the tab's title. */
	startedGame = $state('');
	get aws(): boolean {
		return this.cloud.mode === 'aws';
	}
	/** Subscriptions can be bought (while the sale is being tested: only by admins); else they are "coming soon". */
	get onSale(): boolean {
		return this.cloud.subscriptions === 'live' || !!this.plan?.billing;
	}
	/** They bought a subscription that has not ended (a gift from an admin is not one: they may buy early). */
	get bought(): boolean {
		return !!this.plan?.bought && this.plan.bought !== 'deactivated';
	}
	/** " (coming soon)" after the word subscription, until they are on sale. */
	get soon(): string {
		return this.onSale ? '' : ' (coming soon)';
	}
	/** AWS: a subscription would let them do more. */
	get limited(): boolean {
		return this.aws && !!this.me && !this.guest && !this.plan?.subscribed;
	}
	/** The player's own look ('' = none picked): the whole site, and games whose creator asked for no particular look. */
	artId = $state<string>(pref('art') || '');
	/** The look the open game's creator picked: it wins in that game (null: no game open, or none picked). */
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
		const find = (id: string | null) => (id ? (this.themes[id] as ArtSet) || ART_SETS.find((a) => a.id === id) : undefined);
		return find(this.gameArtId) || find(this.artId) || ART_SETS[0];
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
		this.cloud = r.cloud || { mode: 'local' };
		cognito.useCognito(this.aws ? this.cloud.cognito : null);
		this.me = r.user || null;
		this.plan = r.plan || null;
		this.needTerms = !!r.terms_needed;
		this.sessionMinutes = r.session_minutes || 15;
		if (!this.me) setToken(null);
		this.loaded = true;
	}
	async setDev(u: string): Promise<void> {
		pref('devUser', u || null);
		await this.load();
	}
	/** '' = no choice of my own: the default (Minimalistic). */
	setArt(id: string): void {
		this.artId = id;
		pref('art', id || null);
	}
	async signOut(): Promise<void> {
		await api('/api/signout', {});
		setToken(null);
		this.me = null;
		if (this.aws) cognito.signOut();
	}
}

export const app = new AppState();
whenSignedOut(() => {
	if (app.me) app.expired = true;
	app.me = null;
	setToken(null);
});
whenSubscriptionNeeded((why) => (app.needSub = why));
