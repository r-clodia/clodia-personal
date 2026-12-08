<script lang="ts">
	/*
	 * The three agents of ADR 0002 — clodia (large), ophelia (medium), elia
	 * (small) — and the model each one uses on every provider. A room's
	 * provider picks the row; a provider without a size uses the nearest one
	 * (marked ≈). An admin can override a cell; an empty value restores the
	 * default.
	 */
	import { onMount } from 'svelte';
	import { ApiError, getModelMapping, setModelMapping, type ModelMapping } from '$lib/api/client';
	import { toastError, toastSuccess } from '$lib/stores/toasts';

	export let canEdit = false;

	let data: ModelMapping | null = null;
	let loadError = '';
	let editing: { provider: string; agent: string; value: string } | null = null;

	const ORDER = ['clodia', 'ophelia', 'elia'];

	async function load() {
		try {
			data = await getModelMapping();
			loadError = '';
		} catch (e) {
			loadError = e instanceof ApiError ? e.message : String(e);
		}
	}

	async function save() {
		if (!editing || !data) return;
		const size = data.agents[editing.agent];
		try {
			data = await setModelMapping({ provider: editing.provider, size, model: editing.value.trim() || null });
			toastSuccess('Modelli', `${editing.agent} su ${editing.provider} aggiornato`);
			editing = null;
		} catch (e) {
			toastError('Modelli', e instanceof ApiError ? e.message : String(e));
		}
	}

	onMount(load);
</script>

<section class="card mapping" data-testid="model-mapping-panel">
	<header>
		<h2>I tre agenti</h2>
		<p class="hint">
			<strong>clodia</strong> (grande) · <strong>ophelia</strong> (media, orchestra le stanze) ·
			<strong>elia</strong> (piccola). Il modello dipende dal provider della stanza; ≈ indica la
			taglia più vicina quando il provider non ha quella giusta.
		</p>
	</header>
	{#if loadError}
		<p class="warn">Tabella non disponibile: {loadError}</p>
	{:else if data}
		<div class="table-wrap">
			<table>
				<thead>
					<tr><th>Provider</th>{#each ORDER as a}<th>{a}</th>{/each}</tr>
				</thead>
				<tbody>
					{#each data.providers as row (row.provider)}
						<tr>
							<td class="prov">{row.provider}</td>
							{#each ORDER as a}
								{@const cell = row.agents[a]}
								<td>
									{#if editing && editing.provider === row.provider && editing.agent === a}
										<form on:submit|preventDefault={save} class="edit">
											<input bind:value={editing.value} placeholder="default" />
											<button type="submit" class="btn small">OK</button>
											<button type="button" class="btn small" on:click={() => (editing = null)}>×</button>
										</form>
									{:else}
										<span class:muted={!cell?.model}>{cell?.model ?? '—'}</span>{#if cell?.stand_in}<span class="approx" title="taglia più vicina"> ≈</span>{/if}
										{#if canEdit}
											<button class="link" type="button" title="Cambia"
												on:click={() => (editing = { provider: row.provider, agent: a, value: cell?.model ?? '' })}>✎</button>
										{/if}
									{/if}
								</td>
							{/each}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{:else}
		<p>Caricamento…</p>
	{/if}
</section>

<style>
	.mapping { margin-bottom: 1.2rem; }
	.hint { font-size: 0.85rem; opacity: 0.85; margin: 0.2rem 0 0.6rem; }
	.table-wrap { overflow-x: auto; }
	table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
	th, td { text-align: left; padding: 0.35rem 0.6rem; border-bottom: 1px solid var(--border, #e5e5e5); }
	.prov { font-family: var(--mono, monospace); }
	.muted { opacity: 0.5; }
	.approx { opacity: 0.7; }
	.link { background: none; border: none; cursor: pointer; opacity: 0.6; padding: 0 0.2rem; }
	.edit { display: flex; gap: 0.3rem; }
	.edit input { width: 11rem; }
	.small { font-size: 0.75rem; padding: 0.1rem 0.4rem; }
	.warn { color: var(--warn, #b45309); }
</style>
