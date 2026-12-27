<script lang="ts">
	import { Cpu, Plus, X } from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import { modelCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { ModelConfiguration, ModelHealth, RuntimeMode } from '$lib/types';

	let models = $state<ModelConfiguration[]>([]);
	let healthMap = $state<Record<string, ModelHealth>>({});
	let name = $state('');
	let runtimeMode = $state<RuntimeMode>('external');
	let endpoint = $state('http://localhost:11434');
	let modelIdentifier = $state('qwen3:4b');
	let contextWindow = $state(8192);
	let isDefault = $state(false);
	let showCreate = $state(false);
	let error = $state<string | null>(null);
	let busy = $state(false);

	onMount(() => {
		void load();
	});

	async function load() {
		error = null;
		try {
			models = await appStore.client.listModels();
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to load model configurations';
		}
	}

	async function create(e: SubmitEvent) {
		e.preventDefault();
		const parsed = modelCreateSchema.safeParse({
			name,
			runtime_mode: runtimeMode,
			endpoint,
			model_identifier: modelIdentifier,
			context_window: contextWindow,
			is_default: isDefault
		});
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid model configuration';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			await appStore.client.createModel(parsed.data);
			name = '';
			showCreate = false;
			await load();
			toast.success('Model configuration saved');
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create model configuration';
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function checkHealth(id: string) {
		error = null;
		try {
			const h = await appStore.client.checkModelHealth(id);
			healthMap = { ...healthMap, [id]: h };
			if (h.healthy) {
				toast.success(h.detail);
			} else {
				toast.error(h.detail);
			}
		} catch (err) {
			error = err instanceof Error ? err.message : 'Health check failed';
			toast.error(error);
		}
	}

	async function pull(id: string) {
		busy = true;
		error = null;
		try {
			const h = await appStore.client.pullModel(id);
			healthMap = { ...healthMap, [id]: h };
		} catch (err) {
			error = err instanceof Error ? err.message : 'Model pull failed';
		} finally {
			busy = false;
		}
	}

	async function setDefault(id: string) {
		await appStore.client.updateModel(id, { is_default: true });
		await load();
	}

	async function remove(id: string) {
		await appStore.client.deleteModel(id);
		await load();
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<Cpu class="h-6 w-6 text-teal-400" />
		Model Settings
	</h1>
	<Button
		variant={showCreate ? 'secondary' : 'default'}
		size="sm"
		onclick={() => (showCreate = !showCreate)}
	>
		{#if showCreate}
			<X class="h-4 w-4" />
			Close
		{:else}
			<Plus class="h-4 w-4" />
			Add Model
		{/if}
	</Button>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

{#if showCreate || models.length === 0}
	<form class="card stack" onsubmit={create}>
		<h2>Add Model Configuration</h2>
		<div class="grid-3">
			<label>
				Name
				<input type="text" bind:value={name} required placeholder="Local Qwen3 4B" />
			</label>
			<label>
				Runtime Mode
				<select bind:value={runtimeMode}>
					<option value="external">external</option>
					<option value="managed">managed</option>
				</select>
			</label>
			<label>
				Endpoint
				<input type="url" bind:value={endpoint} required />
			</label>
			<label>
				Model Identifier
				<input type="text" bind:value={modelIdentifier} required />
			</label>
			<label>
				Context Window
				<input type="number" bind:value={contextWindow} min="512" required />
			</label>
			<label style="flex-direction: row; align-items: center; gap: 0.5rem; padding-top: 1.3rem;">
				<input type="checkbox" bind:checked={isDefault} />
				<span>Set as default</span>
			</label>
		</div>
		<div>
			<button type="submit" disabled={busy}>Save Configuration</button>
		</div>
	</form>
{/if}

<div class="card stack">
	<h2>Configured Models</h2>
	{#each models as m (m.id)}
		<div class="card" style="background: var(--bg);">
			<div class="row" style="justify-content: space-between;">
				<div>
					<strong>{m.name}</strong>
					{#if m.is_default}
						<span class="badge ok">default</span>
					{/if}
					<span class="badge">{m.runtime_mode}</span>
					<div class="muted">{m.model_identifier} · {m.endpoint} · ctx {m.context_window}</div>
				</div>
				<div class="row">
					<button type="button" class="secondary" onclick={() => checkHealth(m.id)} disabled={busy}>
						Check Health
					</button>
					<button type="button" class="secondary" onclick={() => pull(m.id)} disabled={busy}>
						Pull Model
					</button>
					{#if !m.is_default}
						<button type="button" class="secondary" onclick={() => setDefault(m.id)}>
							Set Default
						</button>
					{/if}
					<button type="button" class="danger" onclick={() => remove(m.id)}>Delete</button>
				</div>
			</div>
			{#if healthMap[m.id]}
				<div style="margin-top: 0.5rem;">
					<span class="badge {healthMap[m.id].healthy ? 'ok' : 'danger'}">
						{healthMap[m.id].healthy ? 'Healthy' : 'Unavailable'}
					</span>
					<span class="muted" style="margin-left: 0.5rem;">{healthMap[m.id].detail}</span>
				</div>
			{/if}
		</div>
	{/each}
</div>
