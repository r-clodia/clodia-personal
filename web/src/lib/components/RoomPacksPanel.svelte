<script lang="ts">
	/*
	 * The packs active in this room (ADR 0002 §4.1, N2): what the agents can do
	 * here comes from the room. A pack is activated as a whole; any of its
	 * skills can be switched off. Live sessions pick the change at their next
	 * turn. Owner (or admin) only changes it.
	 */
	import { onMount } from 'svelte';
	import { ApiError, getRoomPacks, setRoomPacks, type RoomPacks } from '$lib/api/client';
	import { toastError } from '$lib/stores/toasts';

	export let tier: string;
	export let name: string;
	export let canEdit = false;

	let data: RoomPacks | null = null;
	let loadError = '';
	let busy = false;
	let open: Record<string, boolean> = {};

	async function load() {
		try {
			data = await getRoomPacks(tier, name);
			loadError = '';
		} catch (e) {
			loadError = e instanceof ApiError ? e.message : String(e);
		}
	}

	async function act(body: Parameters<typeof setRoomPacks>[2]) {
		busy = true;
		try {
			const r = await setRoomPacks(tier, name, body);
			data = { ...(data ?? { available: [] }), packs: r.packs, skills_off: r.skills_off };
		} catch (e) {
			toastError('Pack della stanza', e instanceof ApiError ? e.message : String(e));
		} finally {
			busy = false;
		}
	}

	$: active = new Set(data?.packs ?? []);
	$: off = new Set(data?.skills_off ?? []);

	onMount(load);
</script>

<section class="room-packs" data-testid="room-packs-panel">
	<h3>Pack e skill della stanza</h3>
	{#if loadError}
		<p class="warn">Non disponibile: {loadError}</p>
	{:else if !data}
		<p class="hint">Caricamento…</p>
	{:else if !(data.available ?? []).length}
		<p class="hint">Nessun pack installato: installane uno dalla pagina Packs.</p>
	{:else}
		<ul>
			{#each data.available ?? [] as p (p.pack)}
				<li>
					<label class="pack">
						<input type="checkbox" checked={active.has(p.pack)} disabled={!canEdit || busy}
							on:change={() => act({ action: active.has(p.pack) ? 'deactivate' : 'activate', pack: p.pack })} />
						<strong>{p.pack}</strong>
						<span class="count">{p.skills.length} skill</span>
					</label>
					{#if active.has(p.pack) && p.skills.length}
						<button type="button" class="link" on:click={() => (open = { ...open, [p.pack]: !open[p.pack] })}>
							{open[p.pack] ? 'nascondi skill' : 'skill…'}
						</button>
						{#if open[p.pack]}
							<ul class="skills">
								{#each p.skills as s (s)}
									<li>
										<label>
											<input type="checkbox" checked={!off.has(s)} disabled={!canEdit || busy}
												on:change={() => act({ action: off.has(s) ? 'skill_on' : 'skill_off', skill: s })} />
											{s.split('/').slice(1).join('/')}
										</label>
									</li>
								{/each}
							</ul>
						{/if}
					{/if}
				</li>
			{/each}
		</ul>
		<p class="hint">Gli agenti della stanza usano le skill dei pack attivi; il cambio vale dal turno successivo.</p>
	{/if}
</section>

<style>
	.room-packs { margin-bottom: 1rem; }
	h3 { font-size: 0.9rem; margin: 0 0 0.4rem; }
	ul { list-style: none; padding: 0; margin: 0; }
	li { margin: 0.25rem 0; }
	.pack { display: inline-flex; gap: 0.4rem; align-items: center; }
	.count { opacity: 0.6; font-size: 0.8rem; }
	.skills { padding-left: 1.4rem; font-size: 0.85rem; }
	.link { background: none; border: none; color: var(--accent); cursor: pointer; font-size: 0.8rem; padding: 0 0.4rem; }
	.hint { font-size: 0.8rem; opacity: 0.75; }
	.warn { color: var(--warn, #b45309); font-size: 0.85rem; }
</style>
