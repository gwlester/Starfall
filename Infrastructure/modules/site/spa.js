// CloudFront Function (viewer request). The bucket holds one built client for each site (live/, test/); the files in _app/immutable have a hash
// in their names, never change, and serve both, so a page opened before a release still finds its parts. The public pages (the front page and
// "How to play") are files of their own; the app's addresses all load 200.html (SvelteKit's fallback); anything with a file extension is itself.
// Any other address does not exist. The local server does the same (Server/local/server.py); the lists are in Client/src/lib/addresses.json.
var APP = ${app}, GUIDES = ${guides};
// Where the site was before: whoever comes there is sent on, for good, to the same page at the new address. (Not /api/ and /engine/, which do
// not come through here: a page that was open during the move goes on working.)
var FORMER = ${former}, HOME = 'https://${domain}';
var GONE = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Page not found</title>' +
	'<body style="font:16px/1.5 sans-serif;max-width:34em;margin:3em auto;padding:0 1em;color:#e6edf3;background:#0d1117"><h1>Page not found</h1>' +
	'<p>There is nothing at this address. <a style="color:#58a6ff" href="/">To the front page</a></p>';
function handler(event) {
	var r = event.request, page, host = r.headers && r.headers.host ? r.headers.host.value.toLowerCase() : '';
	if (FORMER.indexOf(host) !== -1) {
		var q = r.rawQueryString ? r.rawQueryString() : '';
		return { statusCode: 301, statusDescription: 'Moved Permanently', headers: { location: { value: HOME + r.uri + (q ? '?' + q : '') } } };
	}
	if (r.uri.indexOf('/_app/immutable/') === 0) return r;
	if (r.uri.split('/').pop().indexOf('.') !== -1) page = r.uri;
	else {
		var p = r.uri.split('/').filter(function (x) { return x; });
		if (!p.length) page = '/index.html';
		else if (APP.indexOf(p[0]) !== -1) page = '/200.html';
		else if (p[0] === 'how-to-play' && p.length === 1) page = '/how-to-play.html';
		else if (p[0] === 'how-to-play' && p.length === 2 && GUIDES.indexOf(p[1]) !== -1) page = '/how-to-play/' + p[1] + '.html';
		else return { statusCode: 404, statusDescription: 'Not Found', headers: { 'content-type': { value: 'text/html; charset=utf-8' } }, body: { encoding: 'text', data: GONE } };
	}
	r.uri = '/${folder}' + page;
	return r;
}
