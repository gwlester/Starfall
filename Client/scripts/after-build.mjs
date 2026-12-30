// After `vite build`: the page every address of the app itself gets (200.html) says for search engines that it is not one of
// the public pages, and for link previews (somebody shares a game's address) what the game is.
import { readFileSync, writeFileSync } from 'node:fs';

const page = new URL('../build/200.html', import.meta.url), { name, domain } = JSON.parse(readFileSync(new URL('../../project.json', import.meta.url), 'utf8'));
const about = 'A free turn-based space strategy game in your browser, against friends or AI players.';
const head = `	<title>${name}</title>
		<meta name="robots" content="noindex" />
		<meta name="description" content="${name}: ${about}" />
		<meta property="og:site_name" content="${name}" />
		<meta property="og:title" content="${name}" />
		<meta property="og:description" content="${about}" />
		<meta property="og:image" content="https://${domain}/img/preview.png" />
		<meta name="twitter:card" content="summary_large_image" />
	</head>`;
const html = readFileSync(page, 'utf8');
if (!html.includes('</head>') || html.includes('name="robots"')) throw new Error('200.html is not as expected');
writeFileSync(page, html.replace('</head>', () => head));
