import { expect, test } from './fixtures.ts';
import type { Page } from '@playwright/test';
import { asDevUser, newGame, openGame } from './util.ts';

type At = Record<string, [number, number]>;
/** Where the stars are drawn. */
const stars = (page: Page): Promise<At> => page.locator('[data-star]').evaluateAll((l) => Object.fromEntries(l.map((e) => [e.getAttribute('data-star'), e.getAttribute('transform')!.match(/-?[\d.]+/g)!.slice(0, 2).map(Number)])) as never);
/** Do all pairs of stars lie the other way round (-1) or as before (1) on an axis, compared with axis `from` before? */
function way(a: At, b: At, from: 0 | 1, to: 0 | 1): number {
	const names = Object.keys(a), first = names[0];
	const signs = new Set(names.slice(1).filter((n) => Math.abs(a[n][from] - a[first][from]) > 5).map((n) => Math.sign((a[n][from] - a[first][from]) * (b[n][to] - b[first][to]))));
	expect(signs.size).toBe(1);
	return [...signs][0];
}

// The map can be flipped by each player for themselves; names stay readable, and what is tapped is what is seen.
test('the map flips left to right, top to bottom and on the diagonal', async ({ page, request }) => {
	const id = await newGame(request, 'Flip', { scenario: 'space_gamer_2' }, 1);
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end/ });
	if (await dlg.count()) await page.keyboard.press('Escape');
	const was = await stars(page), button = page.getByRole('button', { name: 'Flip the map' }), menu = page.getByRole('group', { name: 'Flip the map' });
	await button.click();
	await expect(menu.getByRole('button', { name: 'As it was' })).toBeDisabled();
	await menu.getByRole('button', { name: 'Left–right' }).click();
	let now = await stars(page);
	expect([way(was, now, 0, 0), way(was, now, 1, 1)]).toEqual([-1, 1]);
	await page.screenshot({ path: test.info().outputPath('flipped.png') });
	await menu.getByRole('button', { name: 'Top–bottom' }).click();
	now = await stars(page);
	expect([way(was, now, 0, 0), way(was, now, 1, 1)]).toEqual([-1, -1]);
	await menu.getByRole('button', { name: 'Left–right' }).click();
	await menu.getByRole('button', { name: 'Top–bottom' }).click();
	await menu.getByRole('button', { name: 'Diagonal' }).click();
	now = await stars(page);
	expect([way(was, now, 0, 1), way(was, now, 1, 0)]).toEqual([1, 1]);
	await expect(page.locator('.map svg [transform*="rotate"], .map svg [transform*="scale(-"]')).toHaveCount(0);      // nothing is drawn mirrored: names read as ever
	await page.locator('[data-star="Regulus"]').click();                               // closes the menu, opens the star that is there
	await expect(menu).toHaveCount(0);
	const card = page.locator('[data-card="Regulus"]');
	await expect(card).toBeVisible();
	await page.reload();                                                           // remembered on this device, for this game
	await expect.poll(async () => { const s = await stars(page); return s.Regulus ? [way(was, s, 0, 1), way(was, s, 1, 0)] : null; }).toEqual([1, 1]);
	await expect(button).toHaveAttribute('title', /flipped now/);
	await page.setViewportSize({ width: 390, height: 844 });
	await button.click();
	await page.screenshot({ path: test.info().outputPath('phone.png') });
	await menu.getByRole('button', { name: 'As it was' }).click();
	const back = await stars(page);
	expect([way(was, back, 0, 0), way(was, back, 1, 1)]).toEqual([1, 1]);
});

test('a quick start offers no opening purchase', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	const box = page.getByLabel('opening purchase');
	await expect(box).toBeChecked();
	await page.locator('#cScen').selectOption('space_gamer_2');
	await expect(box).toHaveCount(0);
	await expect(page.getByTestId('quickstart')).toContainText('no opening purchase');
	await page.getByTestId('quickstart').scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('quickstart.png') });
	await page.locator('#cScen').selectOption('standard');
	await expect(box).toBeChecked();
});
