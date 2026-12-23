<script lang="ts">
	// License and credits (R44-6). Anyone may read it.
	import { resolve } from '$app/paths';
</script>

<svelte:head><title>License · Starfall</title></svelte:head>

<main class="reading prose">
	<h2>License and credits</h2>
	<p>Starfall is an original game inspired by a classic 1970s board game of space exploration and conquest. Its code, art, rules text and names are its own.</p>

	<h3>The code</h3>
	<p>The source code is under the <b>MIT License</b>: you may use, copy, change and share it, keeping the copyright and license notice.
		Copyright © 2026 Gerald W. Lester. The full text is in the <code>LICENSE</code> file of the source code.</p>

	<h3>Art and text</h3>
	<p>The pictures, the help, the tutorial and the rules text are © 2026 Gerald W. Lester, all rights reserved.
		Creators' maps and themes belong to the players who made them.</p>

	<h3>Real-star maps</h3>
	<p>The real-star maps are made from these catalogues and are shared under the same terms,
		<a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="noopener" target="_blank">Creative Commons Attribution-ShareAlike 4.0</a>:</p>
	<ul>
		<li><b>HYG database v4.1</b> by David Nash (astronexus), CC BY-SA 4.0.</li>
		<li><b>ESA Gaia DR3</b>: this work has made use of data from the European Space Agency (ESA) mission Gaia, processed by the Gaia Data Processing and Analysis Consortium (DPAC). Gaia data are licensed CC BY-SA 3.0 IGO.</li>
	</ul>
	<p class="muted">The stars were flattened to two dimensions and spaced for play, some were left out, and their types were reduced to the game's five; clouds stand where real nebulae are. Each map's description says what it shows.</p>

	<h3>Software used</h3>
	<ul>
		<li>In the browser: Svelte and SvelteKit (MIT).</li>
		<li>On the server: Python; for passkeys, the <code>webauthn</code> library (BSD), with <code>cryptography</code> (Apache 2.0 or BSD) and <code>cbor2</code> (MIT).</li>
		<li>On AWS: Python on AWS Lambda with <code>boto3</code> (Apache 2.0) and <code>cryptography</code> (Apache 2.0 or BSD), which uses <code>cffi</code> (MIT) and <code>pycparser</code> (BSD); sign-in by Amazon Cognito.</li>
	</ul>

	<p><a href={resolve('/help')}>← Help</a> · <a href={resolve('/privacy')}>Privacy</a></p>
</main>

<style>
	.prose li { margin: 4px 0; }
	h3 { margin-top: 1.2em; }
</style>
