// Which branches of a .svelte file are ours. Svelte compiles `{x}` in text to `x ?? ''`, and `value={x}` and
// `bind:value={x}` to "only if it changed"; the coverage counts both sides of each, but nobody wrote them and most cannot
// happen. They are told by where they start: at the end of a plain `{...}`, or at such an attribute. Anything that is
// written as a choice ({#if}, {:else}, {#each} with {:else}, ?:, &&, ||, ??, if) stays.
import { parse } from 'svelte/compiler';

export function compilerBranch(source) {
	const ast = parse(source, { modern: true }), at = new Set(), written = new Set();
	const script = [ast.instance, ast.module].filter(Boolean);
	const walk = (n, parent) => {
		if (!n || typeof n !== 'object') return;
		if (Array.isArray(n)) return void n.forEach((x) => walk(x, parent));
		if (n.type === 'ExpressionTag' || n.type === 'HtmlTag') at.add(n.end - 1).add(n.end);
		if (n.type === 'BindDirective' || (n.type === 'Attribute' && n.name === 'value')) {
			at.add(n.start).add(n.start - 1);
			const e = n.expression ?? [n.value].flat()[0]?.expression;
			if (e) at.add(e.start).add(e.start - 1);
		}
		if (n.type === 'ConditionalExpression') written.add(n.consequent.start).add(n.alternate.start);
		if (n.type === 'LogicalExpression') written.add(n.left.start).add(n.right.start);
		if (n.type === 'IfStatement') written.add(n.consequent.start).add(n.alternate?.start);
		if (n.type === 'AssignmentPattern') written.add(n.right.start);
		if (n.type === 'IfBlock' || n.type === 'EachBlock') written.add((n.test ?? n.expression).end);
		for (const [k, v] of Object.entries(n)) if (k !== 'loc' && k !== 'parent') walk(v, n);
	};
	walk(ast.fragment);
	return (b) => !script.some((s) => b.start >= s.start && b.start < s.end) && at.has(b.start) && !written.has(b.start);
}
