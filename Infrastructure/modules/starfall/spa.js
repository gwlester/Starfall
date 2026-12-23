// CloudFront Function (viewer request): the single-page app's routes all load 200.html (SvelteKit's fallback);
// anything with a file extension, and /api/..., goes through unchanged.
function handler(event) {
	var r = event.request;
	var last = r.uri.split('/').pop();
	if (r.uri.indexOf('/api/') !== 0 && last.indexOf('.') === -1) r.uri = '/200.html';
	return r;
}
