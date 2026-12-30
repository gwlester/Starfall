import { expect, test } from './fixtures.ts';
import { busy, pretendGame } from './pretend.ts';
import { newGame, openGame } from './util.ts';

test.use({ reports: true });
const battle = { type: 'battle', star: 'Sabik', withdrew: [], rounds: [{ round: 1, damage: { p1: 8 }, destroyed: { p1: { corvette: 2 }, p7: { scout: 1 } } }] };
const taken = { type: 'colony_attack', star: 'Regulus', planet: 0, attacker: 'p7', owner: 'p1', outcome: 'conquered', rounds: [{ attackers_lost: {}, bases_lost: { missile_base: 1 } }] };
const arrived = { type: 'arrived', fleet: 'a', name: 'Settlers', star: 'Sabik' };

test('a window tells what happened, losses first; once for each turn, and all turns that were missed', async ({ page }) => {
	const p = await pretendGame(page, busy), dlg = page.locator('[data-turn-report]');
	p.report = { turns: [{ turn: 4, events: [arrived, battle, taken] }, { turn: 3, events: [arrived] }] };
	await p.open();
	await expect(dlg.getByRole('heading', { level: 2 })).toHaveText('What happened in turn 4');       // (a new device: not the whole game)
	await expect(dlg.locator('[data-lost] li')).toHaveText(["Colony at 'Regulus' planet 1: conquered by Alp", "2 corvette at 'Sabik'"]);
	await expect(dlg.locator('[data-lost-small]')).toHaveText("Smaller losses: 1 missile base at 'Regulus' planet 1.");
	await expect(dlg.locator('[data-loss="great"]')).toHaveCount(2);
	await expect(dlg).toContainText("Fleet 'Settlers' arrived at 'Sabik'.");
	await expect(dlg.getByRole('button', { name: 'Dismiss' })).toBeFocused();
	await page.screenshot({ path: test.info().outputPath('report.png') });
	await dlg.getByRole('button', { name: 'Dismiss' }).click();
	await expect(dlg).toHaveCount(0);
	await page.getByRole('tab', { name: 'History' }).click();
	await page.getByRole('tabpanel').getByText('Turn 4').click();
	await expect(page.getByRole('tabpanel').locator('[data-loss="great"]')).toHaveCount(2);
	await page.reload();
	await expect(page.getByTestId('status')).toContainText('Turn 5');
	await expect(page.getByRole('tab', { name: 'History' })).toBeVisible();
	await expect(dlg).toHaveCount(0);
	p.view.turn = 8;                                                              // away for three turns, one of them quiet
	p.report = { turns: [{ turn: 7, events: [arrived] }, { turn: 6, events: [] }, { turn: 5, events: [battle] }, ...p.report.turns] };
	await page.setViewportSize({ width: 390, height: 844 });
	await page.reload();
	await expect(dlg.getByRole('heading', { level: 2 })).toHaveText('What happened in turns 5 to 7');
	await expect(dlg.getByRole('heading', { level: 3 })).toHaveText(['Turn 7', 'Turn 5']);
	await page.screenshot({ path: test.info().outputPath('phone.png') });
	await page.keyboard.press('Escape');
	await expect(dlg).toHaveCount(0);
	p.view.turn = 9;                                                              // nothing happened
	p.report = { turns: [{ turn: 8, events: [] }, ...p.report.turns] };
	await page.reload();
	await expect(page.getByTestId('status')).toContainText('Turn 9');
	await expect(dlg).toHaveCount(0);
});

test('it comes before the production window, when the turn is played while looking on', async ({ page, request }) => {
	const id = await newGame(request, 'Reports', { scenario: 'space_gamer_2', turns: 100 }, 2);
	page.on('dialog', (d) => d.accept());
	await openGame(page, id);
	const dlg = page.locator('[data-turn-report]'), made = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await dlg.getByRole('button', { name: 'Dismiss' }).click({ timeout: 5000 }).catch(() => {});       // (turn 2 may have been quiet)
	await page.locator('[data-fleet-row] button').first().click();
	await page.locator('[data-star="Barnard"]').click({ button: 'right', force: true });
	await page.locator('[data-end]').click();
	await expect(dlg.getByRole('heading', { level: 2 })).toHaveText('What happened in turn 3');
	await expect(made).toHaveCount(0);
	await dlg.getByRole('button', { name: 'Dismiss' }).click();
	await expect(made).toBeVisible();
	await expect(dlg).toHaveCount(0);
});
