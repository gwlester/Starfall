import { describe, expect, it } from 'vitest';
import { count, enter, indent, inline, parse, prefix, wrap, type Block, type Change, type Inline } from './markdown.ts';

const T = (of: Inline[]): string => of.map((x) => (x.t === 'text' ? x.text : x.t === 'br' ? '⏎' : `${x.t}(${T(x.of)})`)).join('');
const B = (all: Block[]): string => all.map((b) => b.t === 'h' ? `h${b.level}[${T(b.of)}]` : b.t === 'p' ? `p[${T(b.of)}]` : b.t === 'hr' ? 'hr' : b.t === 'quote' ? `q[${B(b.of)}]`
	: b.t === 'table' ? `t[${b.head.map(T).join('|')}/${b.rows.map((r) => r.map(T).join('|')).join('/')}:${b.align.join()}]`
	: `${b.ordered ? 'ol' + b.start : 'ul'}[${b.items.map((i) => T(i.text) + (i.of.length ? ' ' + B(i.of) : '')).join('; ')}]`).join(' ');
const md = (s: string) => B(parse(s));

describe('text', () => {
	it.each([
		['**a** *b* ***c*** ~~d~~ __e__ _f_', 'b(a) i(b) b(i(c)) s(d) b(e) i(f)'], ['**a *b* c**', 'b(a i(b) c)'], ['*a **b** c*', 'i(a b(b) c)'], ['snake_case_name 2 * 3 * 4', 'snake_case_name 2 * 3 * 4'],
		['**open', '**open'], ['* a*', '* a*'], ['\\*a\\* \\q', '*a* \\q'], ['a\nb', 'a⏎b'], ['****', '****'], ['5*3*2', '5i(3)2'], ['~a~', '~a~'], ['*a\\**', 'i(a*)']
	])('%s', (s, want) => expect(T(inline(s))).toBe(want));
	it('links, pictures, code and HTML stay what was typed', () => {
		for (const s of ['[a](https://x.org)', '![a](https://x.org/p.png)', '<b onclick="x()">a</b>', '`a`', 'https://x.org', '<script>alert(1)</script>']) expect(md(s)).toBe(`p[${s}]`);
	});
});

describe('blocks', () => {
	it.each([
		['# A\n## B ##\n#C\n\n---\ntext\nmore\n\nnext', 'h1[A] h2[B] p[#C] hr p[text⏎more] p[next]'],
		['- a\n- b\n    - c\n        - d\n            - e\n- f', 'ul[a; b ul[c ul[d ul[e]]]; f]'],
		['- a\n  - b\n    - c', 'ul[a ul[b ul[c]]]'],
		['1. a\n2. b\n    - c\n    - d\n3. e', 'ol1[a; b ul[c; d]; e]'],
		['- a\n    1. b\n    2. c', 'ul[a ol1[b; c]]'], ['3) a\n4) b', 'ol3[a; b]'], ['- a\n\n- b\n\ntext', 'ul[a; b] p[text]'], ['- a\n1. b', 'ul[a] ol1[b]'],
		['- a\n  more\n- b\nlazy', 'ul[a⏎more; b⏎lazy]'], ['text\n- a', 'p[text] ul[a]'], ['-', 'ul[]'], ['-a', 'p[-a]'],
		['- a\n\t- b', 'ul[a ul[b]]'], ['- a\n\n    para\n- b', 'ul[a p[para]; b]'], ['- a\n        - far\n    - near', 'ul[a ul[far] ul[near]]'],
		['> a\n> - b\n>     - c\nd', 'q[p[a] ul[b ul[c]]] p[d]'],
		['| a | b |\n|:-:|--:|\n| 1 | *2* |\n| 3 |\nend', 't[a|b/1|i(2)/3|:center,right] p[end]'], ['a | b\nc', 'p[a | b⏎c]'], ['', ''], ['   \n\n', '']
	])('%j', (s, want) => expect(md(s)).toBe(want));
	it('anything can be read, quickly, and no word is lost', () => {
		const bits = ['- ', '    ', '1. ', '> ', '# ', '**', '*', '_', '~~', '|', '\n', '\n\n', 'word', ' ', '\\', '---', '|-|-|', '\t'];
		let seed = 7;
		const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
		const t = performance.now();
		for (let k = 0; k < 600; k++) {
			const s = Array.from({ length: 150 }, () => bits[rnd(bits.length)]).join('');
			const words = (x: string) => x.split('word').length;
			if (!s.includes('|')) expect(words(JSON.stringify(parse(s)))).toBe(words(s));
			else parse(s);
		}
		for (const s of ['*a '.repeat(680), '> '.repeat(1000), '*'.repeat(2048), '- '.repeat(1000), '**a*'.repeat(500), Array.from({ length: 60 }, (_, i) => ' '.repeat(i * 2) + '- x').join('\n')]) parse(s);
		expect(performance.now() - t).toBeLessThan(5000);
	});
});

describe('the buttons', () => {
	/** `[` and `]` in a text are where the selection begins and ends; a single `|` is the caret. */
	const run = (s: string, f: (s: string, a: number, b: number) => Change | null) => {
		const caret = s.indexOf('^'), a = caret >= 0 ? caret : s.indexOf('['), b = caret >= 0 ? caret : s.indexOf(']') - 1, plain = s.replace(/[[\]^]/g, '');
		const c = f(plain, a, b);
		if (!c) return null;
		const out = plain.slice(0, c.from) + c.put + plain.slice(c.to);
		return c.start === c.end ? out.slice(0, c.start) + '^' + out.slice(c.start) : `${out.slice(0, c.start)}[${out.slice(c.start, c.end)}]${out.slice(c.end)}`;
	};
	it.each([['a [bc] d', 'a **[bc]** d'], ['a **[bc]** d', 'a [bc] d'], ['a[ bc ]d', 'a **[bc]** d'], ['^', '**^**'], ['*[bc]*', '***[bc]***']])('bold %s', (s, want) => expect(run(s, (...x) => wrap(...x, '**'))).toBe(want));
	it.each([['**[a]**', '***[a]***'], ['***[a]***', '**[a]**'], ['*[a]*', '[a]']])('italic %s', (s, want) => expect(run(s, (...x) => wrap(...x, '*'))).toBe(want));
	it.each([
		['bullet', 'x\n[a\nb]\nc', 'x\n[- a\n- b]\nc'], ['bullet', '[- a\n    - b]', '[a\n    b]'], ['number', '[- a\nb]', '[1. a\n2. b]'], ['bullet', '^', '- ^'], ['heading', 'a^b', '## ab^'], ['heading', '# a^', 'a^'], ['quote', '[a\nb]', '[> a\n> b]'], ['quote', '[> a]', '[a]']
	] as const)('%s %j', (kind, s, want) => expect(run(s, (...x) => prefix(...x, kind))).toBe(want));
	it('levels', () => {
		expect(run('- a\n- b^', (...x) => indent(...x, 1))).toBe('- a\n    - b^');
		expect(run('- a\n    - b^', (...x) => indent(...x, -1))).toBe('- a\n- b^');
		expect(run('[- a\n- b]', (...x) => indent(...x, 1))).toBe('[    - a\n    - b]');
	});
	it('Enter goes on with a list, and ends it', () => {
		expect(run('- a^', enter)).toBe('- a\n- ^');
		expect(run('    9. a^', enter)).toBe('    9. a\n    10. ^');
		expect(run('- a\n- ^', enter)).toBe('- a\n^');
		expect(run('a^', enter)).toBeNull();
		expect(run('[- a]', enter)).toBeNull();
	});
	it('counts like the server', () => expect(count('ä😀\r\nx\t')).toBe(5));
});
