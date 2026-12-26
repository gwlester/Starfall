import { expect, test, type Page } from './fixtures.ts';
import { asDevUser, openDemo } from './util.ts';
import { ART_SETS } from '../../src/lib/art/sets.js';

// Whose look is used: the game's when its creator picked one, else the player's own; the player's own elsewhere.
const bg = (page: Page) => page.evaluate(() => document.documentElement.style.getPropertyValue('--bg').trim());
const color = (id: string) => ART_SETS.find((a) => a.id === id)!.ui.bg;

for (const [picked, inGame] of [['retro', 'retro'], ['minimal', 'minimal'], ['', 'parchment']])
	test(`a parchment player in a game with ${picked || 'no'} look picked plays in ${inGame}`, async ({ page }) => {
		page.on('dialog', (d) => d.accept());
		await asDevUser(page, 'player1');
		await page.goto('/account');
		await page.getByLabel('Account look').selectOption('parchment');
		await page.goto('/create');
		await page.getByLabel('Name').fill(`Look ${picked || 'none'}`);
		await page.getByLabel('Players', { exact: true }).selectOption('2');
		await page.getByLabel('Seat 2 kind').selectOption('ai');
		await page.getByLabel('Scenario').selectOption('space_gamer_2');
		await expect(page.getByLabel('Look (art set)')).toHaveValue('any');
		if (picked) await page.getByLabel('Look (art set)').selectOption(picked);
		await page.getByRole('button', { name: 'Create' }).click();
		if (!picked) await expect(page.getByText("Look: Account look (each player's own)")).toBeVisible();
		await page.getByRole('button', { name: /Start/ }).click();
		expect(await bg(page)).toBe(color('parchment'));                    // the details page is the site
		await page.getByRole('link', { name: /Play/ }).first().click();
		await expect(page.getByTestId('status')).toContainText('Turn 1');
		await expect.poll(() => bg(page)).toBe(color(inGame));
		await page.getByRole('link', { name: '← Games' }).click();
		await expect.poll(() => bg(page)).toBe(color('parchment'));         // back on the site
	});

// Lost once, when the map was rewritten: only a faint fade was left. The star swells and brightens, its glow grows.
test('the stars pulse, each on its own rhythm, unless the player asked for less motion', async ({ page }) => {
	await openDemo(page);
	await page.locator('.star').first().waitFor();
	const at = (share: number) => page.locator('.star').first().evaluate((star, share) => {
		const see = (sel: string) => {
			const el = star.querySelector(sel)!, [a] = el.getAnimations(), { duration, delay } = a.effect!.getComputedTiming();
			const running = a.playState === 'running';
			a.pause();
			a.currentTime = delay! + Number(duration) * (20 + share); // a later cycle: before time 0 no animation shows
			const out = { running, opacity: Number(getComputedStyle(el).opacity), size: el.getBoundingClientRect().width };
			a.play();
			return out;
		};
		return { glyph: see('.glyph'), glow: see('.glow') };
	}, share);
	const low = await at(0), high = await at(0.999);
	for (const part of ['glyph', 'glow'] as const) {
		expect(low[part].running).toBe(true);
		expect(high[part].opacity - low[part].opacity).toBeGreaterThan(0.2);
	}
	expect(high.glyph.size / low.glyph.size).toBeGreaterThan(1.15);
	expect(high.glow.size / low.glow.size).toBeGreaterThan(1.5);
	const rhythms = await page.locator('.star .pulse').evaluateAll((all) => all.map((s) => s.getAttribute('style')));
	expect(new Set(rhythms).size).toBeGreaterThan(rhythms.length * 0.9);
	await page.emulateMedia({ reducedMotion: 'reduce' });
	expect(await page.locator('.glyph, .glow').evaluateAll((all) => all.flatMap((s) => s.getAnimations()).length)).toBe(0);
});
