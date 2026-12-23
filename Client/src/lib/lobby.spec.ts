import { describe, expect, it } from 'vitest';
import { gameState, seatLabel, settingsText } from './lobby.ts';

describe('lobby helpers', () => {
	it('says where a game stands', () => {
		expect(gameState({ status: 'lobby' })).toBe('not started');
		expect(gameState({ status: 'finished' })).toBe('finished');
		expect(gameState({ status: 'running', turn: 3, turns: 44 })).toBe('turn 3 of 44');
		expect(gameState({ status: 'running', turn: 3, turns: null, phase: 'opening' })).toBe('turn 3 (no turn limit) (opening purchase)');
	});
	it('names who sits in a seat', () => {
		expect(seatLabel({ kind: 'ai', ai_level: 'cautious' })).toBe('AI (cautious)');
		expect(seatLabel({ kind: 'open', user: 'ann' })).toBe('ann');
		expect(seatLabel({ kind: 'invite', invite: 'bob' })).toBe('invited: bob');
		expect(seatLabel({ kind: 'open' })).toBe('open');
	});
	it('writes the settings as one line', () => {
		const t = settingsText({ turns: null, deadline_days: 3, scenario: 'standard', star_source: 'cards', opening_purchase: true,
			expanded_tech: true, capture_the_flag: true, disasters: 'rare', kicked_policy: 'freeze', rejoin_limit: 2, optional_rules: ['A_simple_growth'] });
		expect(t).toContain('no turn limit');
		expect(t).toContain('3-day turn deadline');
		expect(t).toContain('expanded technology · Capture the Flag · disasters rare');
		expect(t).toContain('leaving player: empire frozen');
		expect(t).toContain('optional rules: A_simple_growth');
	});
});
