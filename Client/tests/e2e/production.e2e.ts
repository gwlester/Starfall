import { expect, test } from './fixtures.ts';
import { newGame, openGame } from './util.ts';

// Step 4 of the new client (R40-2): production and the opening purchase.

test('the opening purchase is bought before turn 1', async ({ page, request }) => {
	const id = await newGame(request, 'Opening', { scenario: 'standard' });
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: 'Opening purchase' });
	await expect(dlg).toBeVisible();
	await dlg.getByLabel('Scouts').fill('3');
	await dlg.getByLabel('Corvettes').fill('9');                                  // 25 EDP, 8 for the scouts: two at most
	await expect(dlg.getByLabel('Corvettes')).toHaveValue('2');
	await expect(dlg.getByTestId('opening-total')).toHaveText(/Spending 24 of 25/);
	await dlg.getByLabel('Corvettes').fill('1');
	await expect(dlg.getByTestId('opening-total')).toHaveText(/Spending 16 of/);
	await dlg.getByRole('button', { name: 'Buy' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByRole('status')).toContainText('Purchase made.');
});

test('production opens by itself when due, adds up the EDP, and is submitted', async ({ page, request }) => {
	const id = await newGame(request, 'Production', { scenario: 'space_gamer_2' }, 3);
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await expect(dlg).toBeVisible();
	await dlg.getByLabel('Factories').fill('5');
	await dlg.getByLabel('Scouts').fill('3');
	await expect(dlg.getByTestId('spend')).toHaveText('spending 28, 20 left over (lost)');
	await dlg.getByLabel('Corvettes').fill('9');
	await expect(dlg.getByLabel('Corvettes')).toHaveValue('2');                   // no more than can be paid
	await expect(dlg.getByTestId('spend')).toHaveText('spending 44, 4 left over (lost)');
	const research = dlg.getByLabel('Research EDP');
	await dlg.getByLabel(/^Research for/).selectOption({ index: 1 });
	await research.focus();
	for (let i = 0; i < 7; i++) await page.keyboard.press('ArrowUp');             // the spinner stops at the 4 that are left
	await expect(research).toHaveValue('4');
	await research.fill('44');
	await expect(research).toHaveValue('4');
	await expect(dlg.getByTestId('spend')).toHaveText('spending 48, 0 left over (lost)');
	await dlg.getByLabel('Emigrants (millions)').fill('5');
	await expect(dlg.getByLabel('Emigrants (millions)')).toHaveValue('0');
	await dlg.getByLabel(/^Research for/).selectOption('');
	await dlg.getByLabel('Corvettes').fill('2');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByTestId('production')).toContainText('submitted');
	await expect(page.getByTestId('production')).toContainText('3 scout, 2 corvette, 5 factory (44 of 48 EDP)');

	// it does not open by itself again this turn
	await page.reload();
	await expect(page.getByTestId('production')).toBeVisible();
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('a colony splits its research between technologies', async ({ page, request }) => {
	const id = await newGame(request, 'Split research', { scenario: 'space_gamer_2', optional_rules: ['F_research_cap'] }, 3);
	const paid: Record<string, number>[] = [];
	page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith('/ask/production')) paid.push(r.postDataJSON().colonies[0].research); });
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	const first = dlg.getByLabel(/^Research for/), one = dlg.getByLabel('Research EDP'), more = dlg.getByLabel(/^Another technology for/);
	await expect(more).toHaveCount(0);                                            // first the first
	await first.selectOption('speed_4');
	await one.fill('25');
	await expect(more.locator('option[value="speed_4"]')).toHaveCount(0);         // not the same again
	const other = (await more.locator('option').nth(1).getAttribute('value'))!;
	await more.selectOption(other);
	const two = dlg.getByLabel(/^EDP for/);
	await two.fill('5');
	await expect(dlg.getByTestId('spend')).toHaveText(/spending 30,/);
	await two.fill('99');                                                         // no more than the rules allow for all of them together (rule F)
	const most = +(await two.inputValue());
	expect(most).toBeGreaterThan(0);
	await one.fill('0');
	await two.fill('5');
	await one.fill('25');
	await dlg.locator('[data-research]').scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('split.png') });
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	expect(paid).toEqual([{ speed_4: 25, [other]: 5 }]);
	const box = page.getByTestId('production');
	await expect(box).toContainText('25 EDP to speed 4, 5 EDP to');
	await box.getByRole('button').first().click();                                // both are there again to change
	await expect(one).toHaveValue('25');
	await expect(two).toHaveValue('5');
	await two.fill('99');
	await dlg.getByRole('button', { name: 'Submit production' }).click();         // the most the page allows is accepted
	await expect(dlg).toHaveCount(0);
	expect(paid[1]).toEqual({ speed_4: 25, [other]: most });
	await box.getByRole('button').first().click();
	await first.selectOption('');                                                 // the first one goes, the other stays
	await expect(first).toHaveValue(other);
	await expect(one).toHaveValue(String(most));
	await one.fill('5');
	await more.selectOption('speed_4');
	await dlg.getByLabel(/^EDP for/).fill('25');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await request.post(`/api/g/${id}/force_turn`, { headers: { 'X-Dev-User': 'player1' }, data: {} });
	await page.reload();
	await expect(page.getByTestId('status')).toContainText('Turn 5');
	await page.getByRole('tab', { name: 'Research' }).click();
	const panel = page.getByRole('tabpanel');
	await expect(panel).toContainText(/25 of 30|25\/30/);
	await expect(panel).toContainText(/\b5 of |\b5\/\d/);
	await page.screenshot({ path: test.info().outputPath('after.png') });
});
