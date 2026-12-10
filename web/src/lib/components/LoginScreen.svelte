<script lang="ts">
	import { instanceProfile, ensureProfileLoaded } from '$lib/stores/instance';
	import { API_BASE_URL as _ABU } from '$lib/api/client';
	import { login } from '$lib/auth/session';

	// --- login (masterkey) ---
	let recovery = '';
	let remember = true;
	let busy = false;
	let error = '';

	async function submitLogin() {
		error = '';
		if (!recovery.trim()) {
			error = 'Incolla la tua masterkey (recovery key)';
			return;
		}
		busy = true;
		try {
			await login(recovery, remember);
			recovery = '';
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busy = false;
		}
	}

	import { onMount } from 'svelte';
	onMount(() => { void ensureProfileLoaded(); });
</script>

<div class="screen">
	<div class="card">
		<div class="brand">
			<!-- Il marchio va mostrato PRIMA che esista una sessione: è qui che
			     chi installa la piattaforma per la propria azienda vede il proprio
			     nome invece del nostro. Per questo `/profile/logo` non chiede
			     autenticazione. -->
			{#if $instanceProfile.branding.logo}
				<img class="brand-img" src={`${_ABU}/profile/logo`} alt="" />
			{:else}
				<img class="brand-img" src="/favicon-32.png" alt="" />
			{/if}
			{$instanceProfile.branding.name || 'Clodia Personal'}
		</div>
		{#if $instanceProfile.branding.legal_name}
			<p class="legal">{$instanceProfile.branding.legal_name}</p>
		{/if}

		<h1>Accedi</h1>
		<p class="note">
			Incolla la tua <strong>masterkey</strong> (recovery key): il server riconosce il tuo
			profilo dalla firma. La chiave resta sul tuo dispositivo, non viene inviata.
		</p>
		<label class="field">
			<span>Masterkey</span>
			<textarea bind:value={recovery} rows="5"
				placeholder="incolla la masterkey/recovery (anche l'intero file va bene)"
				disabled={busy}></textarea>
		</label>
		<label class="remember"><input type="checkbox" bind:checked={remember} disabled={busy} /> Ricordami su questo dispositivo</label>
		{#if error}<div class="err">{error}</div>{/if}
		<button type="button" class="btn" on:click={submitLogin} disabled={busy}>
			{busy ? 'Accesso…' : 'Accedi'}
		</button>
		<!-- Access requests from other people are gone (ADR 0002 R15, N10). -->
	</div>
</div>

<style>
	.screen { min-height: 100vh; display: grid; place-items: center; padding: 24px; background: var(--bg); }
	.card { width: min(460px, 100%); background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px; padding: 26px; display: flex; flex-direction: column; gap: 12px; }
	.brand-img { width: 18px; height: 18px; object-fit: contain; vertical-align: -3px; border-radius: 3px; }
	.brand { font-weight: 800; font-size: 15px; color: var(--fg-muted); }
	.brand .mark { color: var(--accent); }
	h1 { margin: 2px 0 0; font-size: 22px; }
	.note { margin: 0; font-size: 12.5px; color: var(--fg-muted); line-height: 1.5; }
	.field { display: flex; flex-direction: column; gap: 5px; font-size: 12.5px; color: var(--fg-muted); }
	.field textarea { background: rgba(0,0,0,0.25); border: 1px solid var(--border); color: var(--fg); font: inherit; font-size: 13px; padding: 9px 11px; border-radius: 7px; }
	.field textarea { font-family: var(--mono); font-size: 12px; }
	.err { color: var(--danger); font-size: 12px; }
	.remember { display: flex; align-items: center; gap: 7px; font-size: 12.5px; color: var(--fg-muted); }
	.btn { background: var(--accent); border: 1px solid var(--accent); color: var(--accent-fg); font: inherit; font-weight: 700; font-size: 14px; padding: 10px 14px; border-radius: 8px; cursor: pointer; }
	.btn:disabled { opacity: .6; cursor: not-allowed; }
</style>
