<script lang="ts">
	/* Per SEAL level, the provider rooms of that level run on (ADR 0002 §5,
	 * N4): the first connected, unpaused provider whose SEAL covers it. */
	import { onMount } from 'svelte';
	import { getRoomSelection } from '$lib/api/client';

	let selection: Record<string, string | null> | null = null;
	onMount(async () => {
		try { selection = (await getRoomSelection()).selection; } catch { selection = null; }
	});
</script>

{#if selection}
	<section class="sel" data-testid="room-selection">
		<h2>Provider per livello di stanza</h2>
		<table>
			<tbody>
				{#each Object.entries(selection) as [seal, p] (seal)}
					<tr><td>{seal}</td><td>{#if p}{p}{:else}<span class="warn">nessuno: le stanze {seal} non partono</span>{/if}</td></tr>
				{/each}
			</tbody>
		</table>
		<p class="hint">Ogni stanza usa un solo provider con SEAL ≥ al suo; il proprietario può fissarne un altro idoneo.</p>
	</section>
{/if}

<style>
	.sel { margin: 1rem 0; }
	h2 { font-size: 1rem; margin: 0 0 0.4rem; }
	td { padding: 0.2rem 0.8rem 0.2rem 0; font-size: 0.9rem; }
	.hint { font-size: 0.8rem; opacity: 0.75; }
	.warn { color: var(--warn, #b45309); }
</style>
