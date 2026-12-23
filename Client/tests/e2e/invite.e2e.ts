import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Copy an invitation link (R44-5): a friend opens it and takes an open seat in an invitation-only game.

test('a copied invitation link lets a friend into an invitation-only game', async ({ page, context, request }) => {
	await context.grantPermissions(['clipboard-read', 'clipboard-write']);
	const made = await request.post('/api/games', { headers: { 'X-Dev-User': 'player1' }, data: { name: 'Link test', visibility: 'invite', creator_plays: true, seats: [{ kind: 'open' }, { kind: 'open' }], settings: {} } });
	const { id } = await made.json();
	await asDevUser(page, 'player1');
	await page.goto(`/games/${id}`);
	const box = page.getByTestId('invite');
	await box.getByRole('button', { name: 'Copy invitation link' }).click();
	await expect(box.getByRole('status')).toContainText('Link copied');
	const link = await page.evaluate(() => navigator.clipboard.readText());
	expect(link).toMatch(new RegExp(`/games/${id}\\?code=`));
	await asDevUser(page, 'player2');
	await page.goto(link);
	await page.getByRole('button', { name: 'Take this seat' }).click();
	await expect(page.getByText('(you)')).toBeVisible();
});
