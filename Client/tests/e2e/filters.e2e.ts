// The filters over a games list: several choices can be ticked in one pulldown.
import { expect, test } from './fixtures.ts';
import { onAws } from './pretend.ts';

const shot = (page: import('./fixtures.ts').Page, name: string) => (process.env.SF_SHOTS ? page.screenshot({ path: `${process.env.SF_SHOTS}/${name}.png` }) : null);

test('ticking "not started" and "in play" lists every game that is not finished', async ({ page }) => {
	const w = await onAws(page, {});
	const game = (id: string, name: string, status: string, creator: string) => ({ id, name, creator, status, visibility: 'public', created: 1,
		seats: [{ seat: 0, kind: 'open', user: 'x' }, { seat: 1, kind: 'open', user: 'y' }], settings: {}, map: { id: 'frontier', name: 'The Frontier' } });
	w.answers['/api/games'] = { mine: [game('a', 'Waiting', 'lobby', 'ann'), game('b', 'Going', 'running', 'bob'), game('c', 'Zulu', 'finished', 'cy')], open: [], others: [] };
	w.answers['/api/tutorials'] = { lessons: [] };
	await page.goto('/');
	const box = page.locator('#games-mine'), cards = box.locator('[data-game]');
	const head = page.getByRole('button', { name: /^Your games \(/ });
	if (await head.getAttribute('aria-expanded') !== 'true') await head.click();
	await expect(cards).toHaveCount(3);
	await box.getByRole('button', { name: /^Filter/ }).click();
	const state = box.getByRole('button', { name: /: state: / }), list = box.getByRole('group', { name: /: state$/ });
	await state.click();
	await expect(list.getByLabel('any')).toBeChecked();
	await list.getByLabel('not started').check();
	await expect(cards).toHaveCount(1);
	await list.getByLabel('in play').check();                                   // the list stays open for the next tick
	await expect(cards).toHaveCount(2);
	await expect(cards.filter({ hasText: 'Zulu' })).toHaveCount(0);
	await expect(list.getByLabel('any')).not.toBeChecked();
	await expect(state).toHaveText(/not started, in play/);
	await expect(box.getByRole('button', { name: /^Filter/ })).toHaveText('Filter… (1)');
	await shot(page, 'filters');
	await page.setViewportSize({ width: 390, height: 844 });
	await shot(page, 'filters-phone');
	await page.keyboard.press('Escape');
	await expect(list).toHaveCount(0);
	await expect(state).toBeFocused();
	await state.click();
	await list.getByLabel('any').check();
	await expect(cards).toHaveCount(3);
	await box.getByRole('searchbox').click();                                   // a press elsewhere closes the list
	await expect(list).toHaveCount(0);
	await state.click();
	await list.getByLabel('finished').check();
	await box.getByRole('button', { name: 'Clear filters' }).click();
	await expect(cards).toHaveCount(3);
});

test('the filters and the order stay as each player left them', async ({ page }) => {
	const w = await onAws(page, {});
	const game = (id: string, name: string, status: string, created: number) => ({ id, name, creator: 'ann', status, visibility: 'public', created,
		seats: [{ seat: 0, kind: 'open', user: 'x' }, { seat: 1, kind: 'open', user: 'y' }], settings: {}, map: { id: 'frontier', name: 'The Frontier' } });
	const a = game('a', 'Bravo', 'lobby', 3), b = game('b', 'Alpha', 'running', 1), c = game('c', 'Zulu', 'finished', 2);
	w.answers['/api/games'] = { mine: [a, b, c], open: [], others: [] };
	w.answers['/api/tutorials'] = { lessons: [] };
	await page.goto('/');
	const box = page.locator('#games-mine'), cards = box.locator('[data-game]'), head = page.getByRole('button', { name: /^Your games \(/ });
	const unfold = async () => { if (await head.getAttribute('aria-expanded') !== 'true') await head.click(); };
	const filter = box.getByRole('button', { name: /^Filter/ });
	await unfold();
	await filter.click();
	await box.getByRole('button', { name: /: state: / }).click();
	await box.getByLabel('not started').check();
	await box.getByLabel('in play').check();
	await box.getByLabel('Your games: sort').selectOption('name');
	await expect(cards).toHaveText([/Alpha/, /Bravo/]);
	await page.reload();
	await expect(head).toContainText('(2 of 3)');
	await expect(cards).toHaveText([/Alpha/, /Bravo/]);
	await expect(filter).toHaveText('Filter… (1)');
	await page.getByRole('link', { name: 'Help', exact: true }).click();          // away and back, without a reload
	await page.getByRole('link', { name: 'Games', exact: true }).click();
	await expect(cards).toHaveText([/Alpha/, /Bravo/]);
	w.me.user.name = 'bea';                                                      // someone else on this browser
	await page.reload();
	await expect(cards).toHaveCount(3);
	await expect(filter).toHaveText('Filter…');
	w.me.user.name = 'ann';
	w.answers['/api/games'] = { mine: [c], open: [], others: [] };               // one game left, and hidden: the filters can still be cleared
	await page.reload();
	await expect(head).toContainText('(0 of 1)');
	await box.getByRole('button', { name: 'Clear filters' }).click();
	await expect(cards).toHaveCount(1);
	await page.reload();
	await expect(cards).toHaveCount(1);                                          // cleared stays cleared
});
