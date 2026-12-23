import { expect, test } from '@playwright/test';
import { asDevUser, openGame } from './util.ts';
import { ART_SETS } from '../../src/lib/art/sets.js';

test('feedback is sent from any page and the admin sees which', async ({ page }) => {
	await page.goto('/');
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByRole('navigation', { name: 'Main' }).getByRole('button', { name: 'Feedback' }).click();
	const dlg = page.getByRole('dialog', { name: 'Feedback' });
	await dlg.getByRole('button', { name: 'Send' }).click();
	await expect(dlg.getByRole('alert')).toContainText('write something first');
	await dlg.getByLabel('Your feedback').fill('The create form is long.');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/feedback.png` });
	await dlg.getByRole('button', { name: 'Send' }).click();
	await expect(dlg.getByRole('status')).toContainText('your feedback was sent');
	await dlg.getByRole('button', { name: 'Close' }).click();
	await expect(dlg).toHaveCount(0);

	await asDevUser(page, 'player3');                                    // an admin in the test database
	await page.goto('/admin');
	await expect(page.locator('.note', { hasText: 'The create form is long.' }).first()).toContainText('page /create');
});

const BG: Record<string, string> = Object.fromEntries(ART_SETS.map((a) => [a.id, `--bg: ?${a.ui.bg}`]));
for (const look of ['minimal', 'hitech', 'retro', 'parchment'])
	test(`every tab of the game's side panel is in view (${look})`, async ({ page, request }) => {
		const headers = { 'X-Dev-User': 'player1' };
		const made = await request.post('/api/games', { headers, data: { name: `Tabs ${look}`, creator_plays: true, art_set: look,
			seats: [{ kind: 'open' }, { kind: 'ai', ai_level: 'balanced' }], settings: { scenario: 'space_gamer_2' } } });
		const { id } = await made.json();
		await request.post(`/api/games/${id}/start`, { headers, data: {} });
		await openGame(page, id);
		await expect(page.locator('html')).toHaveAttribute('style', new RegExp(BG[look]));      // the look is really on
		await expect(page.locator('[data-tab="chat"] .badge')).toBeVisible();   // the widest it gets
		for (const width of [1280, 390, 360]) {
			await page.setViewportSize({ width, height: 720 });
			await expect(page.locator('.game')).toHaveClass(width > 1000 ? /wide/ : /^(?!.*wide)/);     // the layout has switched
			const out = await page.locator('.sheet').evaluate((el) => {
				const p = el.getBoundingClientRect();
				return [...el.querySelectorAll('[role=tab]')].filter((t) => {
					const b = t.getBoundingClientRect();
					return b.left < p.left - 1 || b.right > p.right + 1;
				}).map((t) => t.textContent);
			});
			expect(out).toEqual([]);
			if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/tabs-${look}-${width}.png` });
		}
	});
