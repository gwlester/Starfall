// The filters over a games list: several choices can be ticked in one pulldown.
import { expect, test } from './fixtures.ts';
import { onAws } from './pretend.ts';

const shot = (page: import('./fixtures.ts').Page, name: string) => (process.env.SF_SHOTS ? page.screenshot({ path: `${process.env.SF_SHOTS}/${name}.png` }) : null);

test('ticking "not started" and "in play" lists every game that is not finished', async ({ page }) => {
	const w = await onAws(page, {});
	const game = (id: string, name: string, status: string, creator: string) => ({ id, name, creator, status, visibility: 'public', created: 1,
		seats: [{ seat: 0, kind: 'open', user: 'x' }, { seat: 1, kind: 'open', user: 'y' }], settings: {}, map: { id: 'original', name: 'Original map' } });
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
