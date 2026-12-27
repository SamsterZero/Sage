<script lang="ts">
	import { toast } from 'svelte-sonner';
	import { page } from '$app/state';
	import AIProvidersSection from '$lib/components/AIProvidersSection.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { apiSettingsSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { HealthStatus } from '$lib/types';

	let activeTab = $state<'providers' | 'api'>(
		page.url.searchParams.get('tab') === 'api' ? 'api' : 'providers'
	);
	let apiUrl = $state(appStore.apiUrl);
	let apiKey = $state(appStore.apiKey);
	let health = $state<HealthStatus | null>(null);
	let error = $state<string | null>(null);

	async function saveAndCheck(e: SubmitEvent) {
		e.preventDefault();
		error = null;
		const parsed = apiSettingsSchema.safeParse({ apiUrl, apiKey });
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid API settings';
			toast.error(error);
			return;
		}
		appStore.setApiSettings(parsed.data.apiUrl, parsed.data.apiKey);
		try {
			health = await appStore.client.health();
			await appStore.refreshContext();
			toast.success('Connected to SAGE API');
		} catch (err) {
			health = null;
			error = toUserErrorMessage(err, 'Health check failed');
			toast.error(error);
		}
	}
</script>

<h1>Application Settings</h1>

<div role="tablist" aria-label="Settings sections" class="row" style="gap: 0.5rem;">
	<button
		type="button"
		role="tab"
		aria-selected={activeTab === 'providers'}
		class={[
			'rounded-lg border px-3.5 py-1.5 text-sm font-medium transition-colors cursor-pointer',
			activeTab === 'providers'
				? 'border-[var(--accent)] bg-[var(--nav-active-bg)] text-[var(--nav-active-text)]'
				: 'border-[var(--border)] bg-transparent text-[var(--muted)] hover:bg-[var(--surface-alt)] hover:text-[var(--text)]'
		]}
		style={activeTab === 'providers' ? '' : 'background: transparent;'}
		onclick={() => (activeTab = 'providers')}
	>
		AI Providers
	</button>
	<button
		type="button"
		role="tab"
		aria-selected={activeTab === 'api'}
		class={[
			'rounded-lg border px-3.5 py-1.5 text-sm font-medium transition-colors cursor-pointer',
			activeTab === 'api'
				? 'border-[var(--accent)] bg-[var(--nav-active-bg)] text-[var(--nav-active-text)]'
				: 'border-[var(--border)] bg-transparent text-[var(--muted)] hover:bg-[var(--surface-alt)] hover:text-[var(--text)]'
		]}
		style={activeTab === 'api' ? '' : 'background: transparent;'}
		onclick={() => (activeTab = 'api')}
	>
		API &amp; Connection
	</button>
</div>

{#if activeTab === 'providers'}
	<AIProvidersSection />
{:else}
	{#if error}
		<div class="error-banner">{error}</div>
	{/if}

	<form class="card stack" onsubmit={saveAndCheck}>
		<h2>API Connection</h2>
		<div class="grid-2">
			<label>
				API Base URL (leave empty to use same-origin / Vite proxy)
				<input type="text" bind:value={apiUrl} placeholder="http://127.0.0.1:8000" />
			</label>
			<label>
				API Key (optional Bearer token)
				<input type="password" bind:value={apiKey} placeholder="SAGE_API_KEY" />
			</label>
		</div>
		<div class="row">
			<button type="submit">Save &amp; Test Connection</button>
		</div>
	</form>

	{#if health}
		<div class="card">
			<h2>Backend Status</h2>
			<p>
				API: <span class="badge ok">{health.status}</span> · Database:
				<span class="badge ok">{health.database}</span> · Foreign Keys:
				<span class="badge {health.foreign_keys ? 'ok' : 'danger'}">
					{health.foreign_keys ? 'ON' : 'OFF'}
				</span>
			</p>
		</div>
	{/if}
{/if}
