import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// How long games are kept (ToDo 2): a game's page shows when the clean-up deletes it.

test('an unstarted game and a finished one show their deletion dates', async ({ page, request }) => {
	const h = { headers: { 'X-Dev-User': 'player3' } };
	const made = await request.post('/api/games', { ...h, data: { name: 'Keep test', creator_plays: true, seats: [{ kind: 'open' }, { kind: 'ai', ai_level: 'cowardly' }], settings: {} } });
	const { id } = await made.json();
	await asDevUser(page, 'player3');
	await page.goto(`/games/${id}`);
	await expect(page.getByTestId('delete-at')).toContainText('Deleted if it has not started on');
	expect((await (await request.post(`/api/games/${id}/start`, { ...h, data: {} })).json()).ok).toBe(true);
	expect((await (await request.post(`/api/admin/games/${id}/end`, { ...h, data: {} })).json()).ok).toBe(true);
	await page.reload();
	await expect(page.getByTestId('delete-at')).toContainText('Finished games are kept 90 days');
});
