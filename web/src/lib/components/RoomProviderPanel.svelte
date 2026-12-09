<script lang="ts">
	/*
	 * The room's provider (ADR 0002 §5, N4): the room's SEAL picks one provider
	 * for every agent in it. The owner can pin another one that covers the
	 * SEAL; when the pinned one cannot serve, the room falls back and says so.
	 */
	import { onMount } from 'svelte';
	import { ApiError, getRoomProvider, setRoomProvider, type RoomProvider } from '$lib/api/client';
	import { toastError } from '$lib/stores/toasts';

	export let tier: string;
	export let name: string;
	export let canEdit = false;

	let data: RoomProvider | null = null;
	let loadError = '';
	let busy = false;

	async function load() {
		try {
			data = await getRoomProvider(tier, name);
			loadError = '';
		} catch (e) {
			loadError = e instanceof ApiError ? e.message : String(e);
		}
	}

	async function pin(value: string) {
		busy = true;
		try {
			await setRoomProvider(tier, name, value || null);
			await load();
		} catch (e) {
			toastError('Provider della stanza', e instanceof ApiError ? e.message : String(e));
		} finally {
			busy = false;
		}
	}

	onMount(load);
</script>

<section class="room-provider" data-testid="room-provider-panel">
	<h3>Provider della stanza</h3>
	{#if loadError}
		<p class="warn">Non disponibile: {loadError}</p>
	{:else if data}
		<p>
			In uso: <strong>{data.effective ?? 'nessuno'}</strong>
			<span class="hint">({data.tier})</span>
			{#if data.fallback}<span class="warn"> — il fissato ({data.pinned}) non è disponibile, ripiego automatico</span>{/if}
		</p>
		{#if data.effective === null}
			<p class="warn">Nessun provider collegato copre il SEAL della stanza: collegane uno in Providers.</p>
		{/if}
		<label>
			Fissa
			<select disabled={!canEdit || busy} value={data.pinned ?? ''} on:change={(e) => pin(e.currentTarget.value)}>
				<option value="">automatico (il primo idoneo)</option>
				{#each data.eligible as p (p)}<option value={p}>{p}</option>{/each}
			</select>
		</label>
	{:else}
		<p class="hint">Caricamento…</p>
	{/if}
</section>

<style>
	.room-provider { margin-bottom: 1rem; font-size: 0.9rem; }
	h3 { font-size: 0.9rem; margin: 0 0 0.4rem; }
	label { display: flex; gap: 0.5rem; align-items: center; }
	.hint { opacity: 0.7; font-size: 0.8rem; }
	.warn { color: var(--warn, #b45309); }
</style>
