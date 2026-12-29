import { expect, test } from './fixtures.ts';
import { asDevUser, newGame, openGame, payFor, unfold } from './util.ts';

// The optional rules Agriculture, Terraforming and Trade, and games of any length.

const RULES = ['J_agriculture', 'K_terraforming', 'L_trade', 'M_overcrowding', 'N_ship_speeds'];

test('traders are bought in the production dialog, and the new research paths are listed', async ({ page, request }) => {
	const id = await newGame(request, 'Economy', { scenario: 'space_gamer_2', turns: 100, optional_rules: RULES }, 3);
	page.on('dialog', (d) => d.accept());                                         // (some EDP is left over)
	await openGame(page, id);
	await expect(page.getByTestId('status')).toContainText('Turn 4 of 100');
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await expect(dlg).toContainText('stay alive but earn nothing, and the colony loses 1 EDP for every 2 million');
	await unfold(dlg);
	await dlg.getByLabel('Small traders').fill('1');
	await dlg.getByLabel('Large traders').fill('9');
	await expect(dlg.getByLabel('Large traders')).toHaveValue('2');               // no more than can be paid
	await dlg.getByLabel('Large traders').fill('0');
	await payFor(dlg, 'terran_farming', 25);
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByTestId('production')).toContainText('1 small trader');
	await request.post(`/api/g/${id}/force_turn`, { headers: { 'X-Dev-User': 'player1' }, data: {} });
	await page.reload();
	await expect(page.getByTestId('status')).toContainText('Turn 5');
	await page.getByRole('tab', { name: 'Research' }).click();
	for (const path of ['Agriculture', 'Terraforming']) await expect(page.getByRole('heading', { name: path })).toBeVisible();
	await page.getByRole('tab', { name: 'Fleets' }).click();
	const row = page.locator('[data-fleet-row]', { hasText: 'Small Traders' });
	await row.getByRole('button').first().click();
	await expect(page.locator('[data-trade]')).toContainText('You need two stars with colonies');
	// a star nobody told me about
	await page.locator('[data-star="Sirius"]').click();
	await page.getByRole('button', { name: "Send 'Small Traders' here" }).click();
	await expect(page.locator('[data-card="Sirius"]')).toContainText('traders go only to stars you have explored or been told about');
	// what my warships do with traders they catch
	await page.getByRole('tab', { name: 'More' }).click();
	await page.getByLabel('Enemy traders').selectOption('capture');
	await page.getByLabel('Traders and transports when outnumbered').selectOption('scatter');
	await page.getByRole('button', { name: 'Use these orders' }).click();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await page.reload();
	await page.getByRole('tab', { name: 'More' }).click();
	await expect(page.getByText(/unarmed ships scatter/).first()).toBeAttached();
	await expect(page.getByText(/enemy traders: make them heave to/).first()).toBeAttached();
});

test('a creator picks a length of 44 turns or more', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	const turns = page.getByLabel('Game length');
	await expect(turns).toHaveAttribute('min', '44');
	await turns.fill('43');
	await page.getByRole('button', { name: 'Create', exact: true }).click();
	await expect(page.getByRole('alert')).toContainText('44 turns or more');
	for (const name of ['J. Agriculture', 'K. Terraforming', 'L. Trade', 'M. Overcrowding', 'N. Ship speeds']) await expect(page.getByText(name)).toBeVisible();
});

// It takes many turns until so many people live anywhere, so the test puts them into what the page is told.
test('the production window warns before an overcrowded colony collapses', async ({ page, request }) => {
	const id = await newGame(request, 'Collapse', { scenario: 'space_gamer_2', turns: 44, optional_rules: ['M_overcrowding'] }, 3);
	await page.route('**/runs/*/view', async (r) => {
		const res = await r.fetch(), v = await res.json();
		Object.assign(v.production.colonies[0], { capacity: 60, population: 102, growth: 20, population_after_growth: 122, crowded: 31, ip: 40, collapse: { at: 120, to: 3 } });
		await r.fulfill({ response: res, json: v });
	});
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ }), warning = dlg.locator('[data-collapse]');
	await expect(dlg.locator('[data-colony] summary').first()).toContainText('will collapse');
	await unfold(dlg);
	await expect(warning).toHaveText('This colony will collapse: only 3 million people will be left. To prevent it, fewer than 120 million may stay.');
	await page.screenshot({ path: test.info().outputPath('collapse.png') });
	await dlg.getByLabel('Emigrants (millions)').fill('2');
	await expect(warning).toBeVisible();
	await dlg.getByLabel('Emigrants (millions)').fill('3');
	await expect(warning).toHaveCount(0);
	await expect(dlg).toContainText('It collapses if 120 million people or more stay.');
});
