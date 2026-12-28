// The Markdown of game descriptions, as data that Markdown.svelte shows: no HTML is ever made from it. Links, pictures, code and HTML stay
// the text they are. A new line in a paragraph is a new line on the page. Lists go inside lists by two spaces or more.
export type Inline = { t: 'text'; text: string } | { t: 'br' } | { t: 'b' | 'i' | 's'; of: Inline[] };
export type Item = { text: Inline[]; of: Block[] };
export type Block =
	| { t: 'h'; level: number; of: Inline[] } | { t: 'p'; of: Inline[] } | { t: 'hr' } | { t: 'quote'; of: Block[] }
	| { t: 'list'; ordered: boolean; start: number; items: Item[] } | { t: 'table'; head: Inline[][]; rows: Inline[][][]; align: string[] };

export const MOST = 2048;                                       // as the server counts (Server/app/describe.py)
const DEEPEST = 12;                                            // lists and quotes inside each other
export const count = (s: string) => [...s.replace(/\r\n?/g, '\n')].length;

const WORD = /[\p{L}\p{N}]/u;

/** Bold, italic and struck out text; a backslash takes a sign's meaning away. */
export function inline(s: string): Inline[] {
	const out: Inline[] = [];
	let text = '';
	const flush = () => { if (text) out.push({ t: 'text', text }); text = ''; };
	for (let i = 0; i < s.length; i++) {
		const c = s[i];
		if (c === '\\' && /[!-/:-@[-`{-~]/.test(s[i + 1] ?? '')) { text += s[++i]; continue; }
		if (c === '\n') { flush(); out.push({ t: 'br' }); continue; }
		if (c === '*' || c === '_' || (c === '~' && s[i + 1] === '~')) {
			let n = 1;
			while (s[i + n] === c) n++;
			const k = c === '~' ? 2 : Math.min(n, 3), mark = c.repeat(k);
			const opens = /\S/.test(s[i + n] ?? '') && !(c === '_' && WORD.test(s[i - 1] ?? ''));
			const end = opens ? closing(s, i + n, mark) : -1;
			if (end > 0 && n <= 3) {
				flush();
				const of = inline(s.slice(i + k, end));
				out.push(c === '~' ? { t: 's', of } : k === 1 ? { t: 'i', of } : k === 2 ? { t: 'b', of } : { t: 'b', of: [{ t: 'i', of }] });
				i = end + k - 1;
				continue;
			}
			text += c.repeat(n);
			i += n - 1;
			continue;
		}
		text += c;
	}
	flush();
	return out;
}

/** Where the text that `mark` opened ends: at a run of just as many signs (or, for a longer run, where it begins or ends). -1: nowhere. */
function closing(s: string, from: number, mark: string): number {
	const c = mark[0];
	for (let i = from; i < s.length; i++) {
		if (s[i] === '\\') { i++; continue; }
		if (s[i] !== c) continue;
		let n = 1;
		while (s[i + n] === c) n++;
		const ends = /\S/.test(s[i - 1]) && !(c === '_' && WORD.test(s[i + n] ?? ''));
		if (ends && (n === mark.length || n === 3)) return i + n - mark.length;
		i += n - 1;
	}
	return -1;
}

const ITEM = /^( *)([-*+]|\d{1,9}[.)])(?: +(.*)|)$/, HEAD = /^ {0,3}(#{1,6})(?: +(.*?))?(?: +#+)? *$/, RULE = /^ {0,3}([-*_])(?: *\1){2,} *$/, QUOTE = /^ {0,3}> ?/;
const DASHES = /^ *\|? *:?-+:? *(\| *:?-+:? *)*\|? *$/;
const cells = (line: string) => {
	const out = [''];
	const s = line.trim().replace(/^\|/, '').replace(/(?<!\\)\|$/, '');
	for (let i = 0; i < s.length; i++)
		if (s[i] === '\\' && s[i + 1] === '|') out[out.length - 1] += s[++i];
		else if (s[i] === '|') out.push('');
		else out[out.length - 1] += s[i];
	return out.map((x) => x.trim());
};
const isTable = (a: string, b: string | undefined) => a.includes('|') && !!b && b.includes('-') && DASHES.test(b) && cells(a).length === cells(b).length;
const begins = (l: string) => HEAD.test(l) || RULE.test(l) || QUOTE.test(l) || ITEM.test(l);

export function parse(text: string): Block[] {
	return blocks(text.replace(/\r\n?/g, '\n').replace(/\t/g, '    ').split('\n'), 0);
}

function blocks(lines: string[], depth: number): Block[] {
	const out: Block[] = [];
	let i = 0;
	while (i < lines.length) {
		const l = lines[i];
		if (!l.trim()) { i++; continue; }
		const h = HEAD.exec(l);
		if (h) { out.push({ t: 'h', level: h[1].length, of: inline(h[2] ?? '') }); i++; continue; }
		if (RULE.test(l)) { out.push({ t: 'hr' }); i++; continue; }
		if (QUOTE.test(l) && depth < DEEPEST) {
			const inner: string[] = [];
			while (i < lines.length && QUOTE.test(lines[i])) inner.push(lines[i++].replace(QUOTE, ''));
			out.push({ t: 'quote', of: blocks(inner, depth + 1) });
			continue;
		}
		if (ITEM.test(l) && depth < DEEPEST) { i = list(lines, i, depth, out); continue; }
		if (isTable(l, lines[i + 1])) {
			const head = cells(l), n = head.length;
			const align = cells(lines[i + 1]).map((c) => (/^:.*:$/.test(c) ? 'center' : c.endsWith(':') ? 'right' : 'left')), rows: Inline[][][] = [];
			for (i += 2; i < lines.length && lines[i].includes('|'); i++) {
				const r = cells(lines[i]);
				rows.push(Array.from({ length: n }, (_, k) => inline(r[k] ?? '')));
			}
			out.push({ t: 'table', head: head.map(inline), rows, align });
			continue;
		}
		const para = [l.trim()];
		for (i++; i < lines.length && lines[i].trim() && !begins(lines[i]) && !isTable(lines[i], lines[i + 1]); i++) para.push(lines[i].trim());
		out.push({ t: 'p', of: inline(para.join('\n')) });
	}
	return out;
}

/** One list from line i on, with what is indented below its items. Returns the line after it. */
function list(lines: string[], i: number, depth: number, out: Block[]): number {
	const first = ITEM.exec(lines[i])!, at = first[1].length, ordered = /\d/.test(first[2]);
	const l: Block & { t: 'list' } = { t: 'list', ordered, start: ordered ? parseInt(first[2]) : 1, items: [] };
	while (i < lines.length) {
		const m = ITEM.exec(lines[i]);
		if (!m || RULE.test(lines[i]) || /\d/.test(m[2]) !== ordered || m[1].length > at + 1 || (l.items.length && m[1].length < at - 1)) break;
		const own = [(m[3] ?? '').trim()], inner: string[] = [];
		for (i++; i < lines.length; i++) {
			const x = lines[i], deep = x.length - x.trimStart().length;
			if (!x.trim()) {                                       // an empty line: the list goes on if the next line belongs to it
				const next = lines.slice(i).find((y) => y.trim());
				if (next === undefined || next.length - next.trimStart().length < at + 2) break;
				inner.push('');
			} else if (deep >= at + 2) (inner.length || begins(x) ? inner : own).push(x);
			else if (inner.length || begins(x)) break;
			else own.push(x);                                      // (a line that goes on without being indented)
		}
		const by = Math.min(...inner.filter((x) => x.trim()).map((x) => x.length - x.trimStart().length));
		l.items.push({ text: inline(own.map((x) => x.trim()).join('\n')), of: blocks(inner.map((x) => x.slice(by)), depth + 1) });
		let k = i;
		while (k < lines.length && !lines[k].trim()) k++;
		const next = ITEM.exec(lines[k] ?? '');
		if (next && next[1].length <= at + 1) i = k;               // (items with empty lines between them are one list)
	}
	out.push(l);
	return i;
}

// ---- the editor's buttons: what they make of the text. Each returns the lines to put in place of [from, to) and what is selected then. ----
export type Change = { from: number; to: number; put: string; start: number; end: number };
const around = (s: string, a: number, b: number) => {
	const from = s.lastIndexOf('\n', a - 1) + 1, e = s.indexOf('\n', b > a && s[b - 1] === '\n' ? b - 1 : b);
	return { from, to: e < 0 ? s.length : e };
};

/** Bold, italic...: put the mark around what is selected, or take it away. */
export function wrap(s: string, a: number, b: number, mark: string): Change {
	while (a < b && /\s/.test(s[a])) a++;
	while (b > a && /\s/.test(s[b - 1])) b--;
	const n = mark.length, run = (i: number, by: number) => { let k = 0; while (s[i + k * by] === mark[0]) k++; return k; };
	const before = run(a - 1, -1), after = run(b, 1), has = (k: number) => (n === 1 ? k === 1 || k === 3 : k >= n);
	if (has(before) && has(after)) return { from: a - n, to: b + n, put: s.slice(a, b), start: a - n, end: b - n };
	return { from: a, to: b, put: mark + s.slice(a, b) + mark, start: a + n, end: b + n };
}

/** Every line selected becomes an item, a heading or a quote; if all are, they become plain again. */
export function prefix(s: string, a: number, b: number, kind: 'bullet' | 'number' | 'heading' | 'quote'): Change {
	const { from, to } = around(s, a, b), lines = s.slice(from, to).split('\n');
	const is = { bullet: /^ *[-*+] +/, number: /^ *\d{1,9}[.)] +/, heading: /^ {0,3}#{1,6} +/, quote: /^ {0,3}> ?/ }[kind];
	const full = lines.filter((l) => l.trim()), all = full.length > 0 && full.every((l) => is.test(l));
	let n = 0;
	const put = lines.map((l) => {
		if (!l.trim() && lines.length > 1) return l;
		const pad = kind === 'heading' || kind === 'quote' ? '' : (/^ */.exec(l) as RegExpExecArray)[0];
		if (all) return (kind === 'quote' || kind === 'heading' ? '' : pad) + l.replace(is, '');
		const bare = kind === 'quote' ? l : l.trimStart().replace(/^([-*+]|\d{1,9}[.)]|#{1,6}) +/, '');
		return pad + { bullet: '- ', number: `${++n}. `, heading: '## ', quote: '> ' }[kind] + bare;
	}).join('\n');
	return { from, to, put, start: a === b ? from + put.length : from, end: from + put.length };
}

/** Items one level deeper (four spaces) or back. */
export function indent(s: string, a: number, b: number, by: 1 | -1): Change {
	const { from, to } = around(s, a, b), put = s.slice(from, to).split('\n').map((l) => (by > 0 ? (l.trim() ? '    ' + l : l) : l.replace(/^ {1,4}/, ''))).join('\n');
	return { from, to, put, start: a === b ? Math.max(from, a + put.length - (to - from)) : from, end: a === b ? Math.max(from, a + put.length - (to - from)) : from + put.length };
}

/** Enter at the end of an item begins the next one; in an empty item it ends the list. null: just a new line. */
export function enter(s: string, a: number, b: number): Change | null {
	if (a !== b) return null;
	const { from } = around(s, a, a), m = /^( *)([-*+]|(\d{1,9})([.)])) +(.*)$/.exec(s.slice(from, a));
	if (!m) return null;
	if (!m[5].trim() && (s[a] ?? '\n') === '\n') return { from, to: a, put: '', start: from, end: from };
	const put = `\n${m[1]}${m[3] ? +m[3] + 1 + m[4] : m[2]} `;
	return { from: a, to: a, put, start: a + put.length, end: a + put.length };
}
