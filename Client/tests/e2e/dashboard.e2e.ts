import { expect, test } from './fixtures.ts';
import { asDevUser } from './util.ts';

// The Games page: the lists filter and sort (folding: folded.e2e.ts).

test('open games filter by time limit, open seats and seats, and sort by name', async ({ page, request }) => {
	const tag = 'F' + Date.now().toString(36);
	const make = (name: string, seats: number, settings: object) => request.post('/api/games', {
		headers: { 'X-Dev-User': 'player3' },
		data: { name: `${tag} ${name}`, seats: Array.from({ length: seats }, () => ({ kind: 'open' })), settings }
	});
	for (const r of [await make('Bravo', 2, { deadline_minutes: 5 }), await make('Alpha', 4, { deadline_days: 3 }),
		await make('Charlie', 3, { deadline_days: 1 })]) expect((await r.json()).ok).toBe(true);
	await asDevUser(page, 'player1');
	const box = page.locator('#games-open');
	const label = 'Open games you can join';
	const tick = async (field: string, choice: string, on = true) => {
		await box.getByRole('button', { name: `${label}: ${field}: ` }).click();
		await box.getByRole('group', { name: `${label}: ${field}`, exact: true }).getByLabel(choice).setChecked(on);
		await page.keyboard.press('Escape');
	};
	const filterBtn = box.getByRole('button', { name: `Filter ${label}` });
	await expect(filterBtn).toHaveAttribute('aria-expanded', 'false');
	await filterBtn.click();
	await box.getByLabel(`${label}: name contains`).fill(tag);
	await expect(filterBtn).toHaveText('Filter… (1)');
	await expect(box.locator('[data-game]')).toHaveCount(3);
	await expect(page.getByRole('button', { name: new RegExp(`${label} \\(3 of \\d+\\)`) })).toBeVisible();
	await box.getByLabel(`${label}: sort`).selectOption('name');
	await expect(box.locator('[data-game]')).toHaveText([/Alpha/, /Bravo/, /Charlie/]);
	await tick('turn time', 'real time');
	await expect(box.locator('[data-game]')).toHaveText([/Bravo/]);
	await tick('turn time', 'multi-day');                                            // both kinds now
	await expect(box.locator('[data-game]')).toHaveCount(3);
	await tick('turn time', 'real time', false);
	await expect(box.locator('[data-game]')).toHaveText([/Alpha/, /Charlie/]);
	await box.getByLabel(`${label}: open seats`).selectOption('3');                // the creator sits in one of 4
	await expect(box.locator('[data-game]')).toHaveText([/Alpha/]);
	await tick('seats', '2');
	await expect(box).toContainText('No games match these filters.');
	await box.getByRole('button', { name: 'Clear filters' }).click();
	await expect(box.getByLabel(`${label}: name contains`)).toHaveValue('');
	await expect(box.getByLabel(`${label}: sort`)).toHaveValue('name');         // clearing keeps the order
});
