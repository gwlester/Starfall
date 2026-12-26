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
