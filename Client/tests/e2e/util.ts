import type { Locator } from '@playwright/test';
import { expect, type APIRequestContext, type Page } from './fixtures.ts';

export async function asDevUser(page: Page, user: string) {
	await page.goto('/');
	await page.getByLabel('Dev mode: act as a test user').selectOption(user);
	await expect(page.locator(`header [title="signs in as ${user}"]`)).toContainText('(dev)');
}

/** The dev server's demo game, opened from the lobby. */
export async function openDemo(page: Page, user = 'player1') {
	await asDevUser(page, user);
	await page.locator('[data-game="Demo"]').first().getByRole('link', { name: 'Play' }).click();
	await expect(page.getByTestId('status')).toContainText('Turn');
}

/** A started game for player1 and one AI, with `turns` turns forced through. Returns its id. */
export async function newGame(request: APIRequestContext, name: string, settings: Record<string, unknown>, turns = 0): Promise<string> {
	const headers = { 'X-Dev-User': 'player1' };
	const made = await request.post('/api/games', { headers, data: { name, creator_plays: true, seats: [{ kind: 'open' }, { kind: 'ai', ai_level: 'balanced' }], settings } });
	const { id } = await made.json();
	expect(id).toBeTruthy();
	expect((await (await request.post(`/api/games/${id}/start`, { headers, data: {} })).json()).ok).toBe(true);
	for (let i = 0; i < turns; i++) await request.post(`/api/g/${id}/force_turn`, { headers, data: {} });
	return id;
}

export async function openGame(page: Page, id: string, user = 'player1') {
	await asDevUser(page, user);
	await page.goto(`/play/${id}`);
	await expect(page.getByTestId('status')).toContainText('Turn');
}

/** Open the Games page's "Learn to play" box (it starts closed for signed-in players). */
export async function openLessons(page: Page) {
	const box = page.locator('details.learn');
	await box.waitFor();
	if (!(await box.evaluate((d) => (d as HTMLDetailsElement).open))) await box.locator('summary').click();
}

/** Open every folded section in a part of the page, those inside others too (not the single technologies). */
export async function unfold(where: Locator) {
	await expect(where.locator('details.fold').first()).toBeVisible();
	await where.locator('details.fold').evaluateAll((all) => all.forEach((d) => ((d as HTMLDetailsElement).open = true)));
}
/** The More tab of a game, with its sections open (they start closed). */
export async function openMore(page: Page) {
	await page.getByRole('tab', { name: /^More/ }).click();
	await unfold(page.getByRole('tabpanel'));
}
/** Put EDP into a technology in the production window, whose sections are open. */
export async function payFor(where: Locator, tech: string, ip: number) {
	const t = where.locator(`[data-tech="${tech}"]`);
	if (!(await t.evaluate((d) => (d as HTMLDetailsElement).open))) await t.locator('summary').click();
	await t.getByRole('spinbutton').fill(String(ip));
}
