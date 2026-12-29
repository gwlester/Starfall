<script lang="ts" generics="T extends string | number">
	// A pulldown in which several choices can be ticked at once; none ticked means any.
	let { value, options, label, any = 'any', onchange }: {
		value: T[]; options: [T, string][]; label: string; any?: string; onchange: (v: T[]) => void;
	} = $props();
	let open = $state(false), root: HTMLElement | undefined = $state(), button: HTMLElement | undefined = $state();
	const id = $props.id();
	const chosen = $derived(options.filter(([v]) => value.includes(v)).map(([, t]) => t).join(', ') || any);
	const toggle = (v: T) => onchange(options.map(([x]) => x).filter((x) => (x === v) !== value.includes(x)));
	function key(e: KeyboardEvent) {
		if (e.key !== 'Escape' || !open) return;
		open = false;
		button?.focus();
	}
	const outside = (t: EventTarget | null) => !!t && !root?.contains(t as Node);
</script>

<svelte:window onpointerdown={(e) => { if (open && outside(e.target)) open = false; }} />
<!-- svelte-ignore a11y_no_static_element_interactions (Escape and leaving with Tab close the list; its parts are real controls) -->
<div class="multi" bind:this={root} onkeydown={key} onfocusout={(e) => { if (outside(e.relatedTarget)) open = false; }}>
	<button type="button" bind:this={button} aria-expanded={open} aria-controls={id} aria-label={`${label}: ${chosen}`} title={chosen} onclick={() => (open = !open)}>
		<span class="text">{chosen}</span><span aria-hidden="true">▾</span></button>
	{#if open}
		<div class="list" {id} role="group" aria-label={label}>
			<label><input type="checkbox" checked={!value.length} onchange={(e) => { onchange([]); e.currentTarget.checked = true; }} /> {any}</label>
			{#each options as [v, t] (v)}<label><input type="checkbox" checked={value.includes(v)} onchange={() => toggle(v)} /> {t}</label>{/each}
		</div>
	{/if}
</div>

<style>
	.multi { position: relative; flex: 1; min-width: 0; max-width: 11rem; }
	.multi > button { display: flex; gap: 6px; align-items: center; width: 100%; color: var(--text); background: var(--panel); text-align: left; }
	.text { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.list { position: absolute; z-index: 20; top: calc(100% + 2px); right: 0; min-width: 100%; width: max-content; max-width: 16rem; max-height: 16rem; overflow-y: auto;
		padding: 4px; border: 1px solid var(--border); border-radius: 8px; background: var(--panel); box-shadow: 0 4px 14px rgb(0 0 0 / 0.35); }
	.list label { display: flex; gap: 6px; align-items: center; padding: 5px 6px; cursor: pointer; overflow-wrap: anywhere; }
	.list input { flex: none; }
</style>
