// Test coverage of the client (ToDo item 9): the unit tests and the click-through tests together. See scripts/coverage.sh.
// The app's own code only: no libraries, no tests. Not measured: the service worker (the browser runs it apart from the
// page; tests/e2e/pwa.e2e.ts tests it).
export const coverageOptions = {
	name: 'Starfall client',
	entryFilter: (/** @type {{ url: string }} */ e) => /\/_app\/|\/src\//.test(e.url),
	sourceFilter: (/** @type {string} */ p) => !/_app\//.test(p) && /(^|\/)src\/(lib|routes)\/.*\.(svelte|ts|js)$/.test(p) && !/node_modules|\.spec\./.test(p),
	sourcePath: (/** @type {string} */ p) => p.replace(/^.*?(src\/)/, '$1'),
	cleanCache: false,
	clean: false,
	logging: 'error'
};
