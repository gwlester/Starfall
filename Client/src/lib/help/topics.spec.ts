import { describe, expect, it } from 'vitest';
import { SECTIONS, TOPICS, allowed, inGame, search } from './topics.ts';

const ids = (roles: string[] | null, dev = false) => TOPICS.filter((t) => allowed(t, roles, dev)).map((t) => t.id);

describe('help topics', () => {
	it('each has a known section and a unique id', () => {
		expect(new Set(TOPICS.map((t) => t.id)).size).toBe(TOPICS.length);
		for (const t of TOPICS) expect(SECTIONS).toContain(t.section);
	});
	it('show only what the reader may do', () => {
		expect(ids(null)).toEqual(['about', 'account', 'install']);
		const joiner = ids(['join']);
		expect(joiner).toContain('move');
		expect(joiner).toContain('tutorial');
		expect(joiner).not.toContain('create');
		expect(joiner).not.toContain('admin-users');
		expect(joiner).not.toContain('others');
		expect(joiner).not.toContain('dev');
		expect(ids(['join', 'creator'])).toContain('manage');
		expect(joiner).toContain('maps');
		expect(joiner).not.toContain('maps-make');
		expect(ids(['join', 'creator'])).toEqual(expect.arrayContaining(['maps-make', 'maps-share', 'map-format']));
		expect(ids(['admin'])).toContain('admin-maps');
		expect(ids(['join', 'view'])).toContain('others');
		const admin = ids(['admin']);
		expect(admin).toContain('admin-users');
		expect(admin).toContain('others');                       // admins see games in play too
		expect(ids(['join'], true)).toContain('dev');
	});
	it('on AWS, the Cognito and subscription topics replace the local ones', () => {
		const aws = (roles: string[] | null) => TOPICS.filter((t) => allowed(t, roles, false, 'aws')).map((t) => t.id);
		expect(aws(null)).toEqual(['about', 'account-aws', 'install']);
		expect(aws(['join'])).toContain('subscription');
		expect(ids(['join'])).not.toContain('subscription');
		expect(aws(['admin'])).toEqual(expect.arrayContaining(['admin-users-aws']));
		expect(aws(['admin'])).not.toContain('admin-users');
	});
	it('in a game, leave out options the game does not use', () => {
		const t = (id: string) => TOPICS.find((x) => x.id === id)!;
		const off = { expanded_tech: false, disasters: 'off', bioweapons: false, capture_the_flag: false, optional_rules: [] };
		expect(inGame(t('move'), off)).toBe(true);
		expect(inGame(t('create'), off)).toBe(false);
		expect(['capital', 'disasters', 'expanded', 'advantages', 'bioweapons'].map((id) => inGame(t(id), off))).toEqual([false, false, false, false, false]);
		const on = { expanded_tech: true, disasters: 'rare', bioweapons: true, capture_the_flag: true, optional_rules: ['G_racial_advantages', 'I_life_support'] };
		expect(['capital', 'disasters', 'expanded', 'advantages', 'bioweapons'].map((id) => inGame(t(id), on))).toEqual([true, true, true, true, true]);
	});
	it('search matches every word, in title or text', () => {
		expect(search(TOPICS, 'transport colonists').map((t) => t.id)).toContain('colonize');
		expect(search(TOPICS, 'zzzz')).toEqual([]);
		expect(search(TOPICS, '  ')).toHaveLength(TOPICS.length);
	});
});
