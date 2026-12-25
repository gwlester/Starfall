// CloudFront Function (viewer request). The bucket holds one built client for each site (live/, test/); the files in _app/immutable have a hash
// in their names, never change, and serve both, so a page opened before a release still finds its parts. The single-page app's routes all
// load 200.html (SvelteKit's fallback); anything with a file extension is itself.
function handler(event) {
	var r = event.request;
	if (r.uri.indexOf('/_app/immutable/') === 0) return r;
	r.uri = '/${folder}' + (r.uri.split('/').pop().indexOf('.') === -1 ? '/200.html' : r.uri);
	return r;
}
