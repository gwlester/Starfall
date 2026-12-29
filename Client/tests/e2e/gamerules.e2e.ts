import { expect, test } from './fixtures.ts';
import { asDevUser } from './util.ts';

test('the creator changes the optional rules of a game until another player joins', async ({ page, request }) => {
	const as = (u: string) => ({ headers: { 'X-Dev-User': u } });
	const made = await request.post('/api/games', { ...as('player1'), data: { name: `Rules ${Date.now()}`, creator_plays: true, seats: [{ kind: 'open' }, { kind: 'open' }], settings: { turns: null, optional_rules: ['D_weaker_shields'] } } });
	const { id } = await made.json();
	await asDevUser(page, 'player1');
	await page.goto(`/games/${id}`);
	const box = page.locator('[data-rules]'), told = page.getByTestId('game-settings');
	await box.getByRole('button', { name: 'Change the optional rules' }).click();
	await box.getByLabel('V. Sensor buoys').check();
	await box.getByLabel('D. Weaker planet shields').uncheck();
	await box.getByRole('button', { name: 'Save the rules' }).click();
	await expect(box.getByRole('alert')).toContainText('Pick rule D');                          // what goes wrong stays on the screen, with what was picked
	await expect(box.getByLabel('V. Sensor buoys')).toBeChecked();
	await page.screenshot({ path: test.info().outputPath('rules.png'), fullPage: true });
	await box.getByLabel('D. Weaker planet shields').check();
	await box.getByRole('button', { name: 'Save the rules' }).click();
	await expect(told).toContainText('V. Sensor buoys');
	await page.screenshot({ path: test.info().outputPath('details.png'), fullPage: true });
	await box.getByRole('button', { name: 'Change the optional rules' }).click();
	await box.getByRole('button', { name: 'Cancel' }).click();
	expect((await (await request.post(`/api/games/${id}/join`, { ...as('player2'), data: { seat: 1 } })).json()).ok).toBe(true);
	await page.reload();
	await expect(box).toHaveText('Another player has joined, so the optional rules can no longer be changed.');
	await asDevUser(page, 'player2');
	await page.goto(`/games/${id}`);
	await expect(told).toContainText('V. Sensor buoys');
	await expect(box).toHaveCount(0);
});
