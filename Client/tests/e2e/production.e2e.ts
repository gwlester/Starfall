import { expect, test } from '@playwright/test';
import { newGame, openGame } from './util.ts';

// Step 4 of the new client (R40-2): production and the opening purchase.

test('the opening purchase is bought before turn 1', async ({ page, request }) => {
	const id = await newGame(request, 'Opening', { scenario: 'standard' });
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: 'Opening purchase' });
	await expect(dlg).toBeVisible();
	await dlg.getByLabel('Scouts').fill('3');
	await dlg.getByLabel('Corvettes').fill('9');
	await expect(dlg.getByTestId('opening-total')).toHaveClass(/err/);
	await expect(dlg.getByRole('button', { name: 'Buy' })).toBeDisabled();
	await dlg.getByLabel('Corvettes').fill('1');
	await expect(dlg.getByTestId('opening-total')).toHaveText(/Spending 16 of/);
	await dlg.getByRole('button', { name: 'Buy' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByRole('status')).toContainText('Purchase made.');
});

test('production opens by itself when due, adds up the IP, and is submitted', async ({ page, request }) => {
	const id = await newGame(request, 'Production', { scenario: 'space_gamer_2' }, 3);
	await openGame(page, id);
	const dlg = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await expect(dlg).toBeVisible();
	await dlg.getByLabel('Factories').fill('5');
	await dlg.getByLabel('Scouts').fill('3');
	await expect(dlg.getByTestId('spend')).toHaveText('spending 28, 20 left over (lost)');
	await dlg.getByLabel('Corvettes').fill('9');
	await expect(dlg.getByTestId('spend')).toHaveText('spending 100, 52 too much');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg.getByRole('alert')).toBeVisible();
	await dlg.getByLabel('Corvettes').fill('2');
	await dlg.getByRole('button', { name: 'Submit production' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(page.getByTestId('production')).toContainText('submitted');
	await expect(page.getByTestId('production')).toContainText('3 scout, 2 corvette, 5 factory (44 of 48 IP)');

	// it does not open by itself again this turn
	await page.reload();
	await expect(page.getByTestId('production')).toBeVisible();
	await expect(page.getByRole('dialog')).toHaveCount(0);
});
