import { expect, test } from './fixtures.ts';

// The installable app (R40-10): a manifest, icons, and a service worker that opens the client without a connection.
test.use({ serviceWorkers: 'allow' });

test('the app can be installed and opens offline', async ({ page, context, request }) => {
	const m = await (await request.get('/manifest.webmanifest')).json();
	expect(m.name).toBe('Sun Barons');
	expect((await request.get('/icon-192.png')).ok()).toBe(true);
	expect((await request.get('/favicon.ico')).ok()).toBe(true);

	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
	await page.evaluate(async () => { await navigator.serviceWorker.ready; });
	await context.setOffline(true);
	await page.reload();
	await expect(page.getByText('The server cannot be reached')).toBeVisible();
	await context.setOffline(false);
});

test('a missing file is not answered with the app page', async ({ request }) => {
	expect((await request.get('/nothing-here.png')).status()).toBe(404);
	expect((await request.get('/play/some-game')).headers()['content-type']).toContain('text/html');
});
