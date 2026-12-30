import { describe, expect, it } from 'vitest';
import { gameState, seatLabel, settingsList, settingsText, timeLeft, timeLimit, RECORD, newName, recordText, templateText, terranGoal } from './lobby.ts';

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
	it('writes the settings as rows and as one line', () => {
		const st = { turns: null, deadline_days: 3, scenario: 'standard', opening_purchase: true,
			expanded_tech: true, capture_the_flag: true, disasters: 'rare', kicked_policy: 'freeze', rejoin_limit: 2, optional_rules: ['A_simple_growth'] };
		const rows = Object.fromEntries(settingsList(st, undefined, { A_simple_growth: 'A. Simple growth' }));
		expect(rows['Game length']).toBe('no turn limit');
		expect(rows['Turn time limit']).toBe('3 days per turn');
		expect(rows['Missing the time limit']).toBe('the player leaves the game');
		expect(rows['A player who leaves']).toBe('their empire is frozen');
		expect(rows['Other optional rules']).toBe('A. Simple growth');
		expect(rows['Colonies share research']).toMatch(/^off /);                     // a game from before the rule
		expect(settingsText({ ...st, shared_research: true })).toContain('Colonies share research: on (the EDP');
		expect(settingsText({ ...st, optional_rules: [] })).toContain('Other optional rules: none');
		const t = settingsText({ ...st, deadline_days: null, deadline_minutes: 5, missed_turn: 'skip' });
		expect(t).toContain('Turn time limit: 5 minutes per turn (real time)');
		expect(t).toContain('the turn is skipped');
		expect(settingsText({ ...st, deadline_days: null })).not.toContain('Missing');
	});
	it('says how many terran planets win', () => {
		const of = (st: object) => settingsList({ win_conditions: ['terran10', 'pop500'], ...st }, undefined, { terran10: 'x', pop500: 'P' }).find(([k]) => k === 'Ways to win')![1];
		expect(of({ terran_goal: 17 })).toBe('Control 17 terran planets; P');
		expect(of({})).toBe('Control 10 terran planets; P');                          // a game from before
		expect(of({ terran_goal: 9, terran_about: true })).toContain('about 9 terran');
		const o = { maps: [{ id: 'a', terran_goal: 6 }], random_map: { terran_goal_per_star: 0.18 } };
		expect([terranGoal(o, 'a', 0), terranGoal(o, null, 54), terranGoal(o, null, 10)]).toEqual([6, 10, 3]);
	});
	it('has no opening purchase in a quick start', () => {
		const of = (st: object) => settingsList(st).find(([k]) => k === 'Opening purchase')![1];
		expect(of({ scenario: 'space_gamer_2', opening_purchase: true })).toContain('none');
		expect(of({ scenario: 'standard', opening_purchase: true })).toBe('on');
	});
	it('counts down the time left', () => {
		expect(timeLeft(1000 + 247, true, 1000)).toBe('4:07');
		expect(timeLeft(1000, true, 2000)).toBe('0:00');
		expect(timeLeft(1000 + 2 * 86400 + 5 * 3600 + 59, false, 1000)).toBe('2 d 5 h');
		expect(timeLeft(1000 + 3 * 3600, false, 1000)).toBe('3 h');
		expect(timeLeft(1000 + 600, false, 1000)).toBe('under 1 h');
		expect(timeLeft(null, false, 1000)).toBe('');
		expect(timeLimit({ deadline_minutes: 1 })).toBe('1 minute per turn (real time)');
		expect(timeLimit({})).toBe('no time limit');
	});
});

describe('a player\'s record', () => {
	const r = { games: 3, won: 1, lost: 2, resigned: 1, kicked: 0, finished: 2, points: 35, average_points: 17.5, average_place: 1.5, average_empires: 3 };
	it('in rows', () => {
		const say = Object.fromEntries(RECORD.map(([k, f]) => [k, f(r)]));
		expect(say).toMatchObject({ Games: '3', Won: '1', Lost: '2', 'Average points': '17.5', 'Average place': '1.5 of 3' });
		expect(RECORD.at(-1)![1]({ ...r, finished: 0 })).toBe('–');
	});
	it('as others see it', () => {
		expect(recordText(undefined)).toBe('');
		expect(recordText({ games: 0 })).toBe('no games against people yet');
		expect(recordText({ games: 1, won: 1 })).toBe('1 game against people, 1 won');
		expect(recordText({ games: 5, won: 2, resigned: 1, kicked: 2 })).toBe('5 games against people, 2 won; resigned from 1, removed from 2 for missing the time limit');
	});
});

describe('templates', () => {
	const seats = [{ kind: 'open' }, { kind: 'open' }, { kind: 'ai' }], maps = [{ id: 'frontier', name: 'The Frontier', stars: 54 }];
	it('in a line', () => {
		expect(templateText({ seats, settings: { map_id: 'frontier', turns: 44, deadline_days: 3 } }, maps)).toBe('The Frontier (54 stars) · 3 players (2 open, 1 AI) · 44 turns · 3 days per turn');
		expect(templateText({ seats: seats.slice(0, 2), random_stars: 80, settings: { turns: null, disasters: 'rare', bioweapons: true, optional_rules: ['a', 'b'], expanded_tech: true, capture_the_flag: true } }, maps))
			.toBe('a new random map (80 stars) · 2 players (2 open) · no turn limit · no time limit · expanded technology · Capture the Flag · disasters: rare · bioweapons · 2 optional rules');
		expect(templateText({ seats, settings: { map_id: 'x' } }, maps)).toContain('its map is gone');
	});
	it('names for copies', () => {
		expect(newName('Long', ['Long'])).toBe('Long (copy)');
		expect(newName('Long (copy)', ['Long', 'long (COPY)', 'Long (copy 2)'])).toBe('Long (copy 3)');
		expect(newName('x'.repeat(60), [])).toHaveLength(60);
	});
});
