<script lang="ts">
	import {
		Bot,
		CheckCircle2,
		KeyRound,
		Pencil,
		Plus,
		RefreshCw,
		Trash2,
		Wifi
	} from '@lucide/svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import ProviderIcon from '$lib/components/ProviderIcon.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import Switch from '$lib/components/ui/Switch.svelte';
	import { modelCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type {
		AgentModelAssignment,
		AgentName,
		ModelConfiguration,
		ModelHealth,
		ProviderDescriptor,
		ProviderType,
		RuntimeMode
	} from '$lib/types';

	const AGENT_LABELS: { agent: AgentName; title: string; subtitle: string }[] = [
		{
			agent: 'problem_analyst',
			title: 'Problem Analyst',
			subtitle: 'Extracts stakeholders, requirements, constraints, and open questions'
		},
		{
			agent: 'solution_architect',
			title: 'Solution Architect',
			subtitle: 'Evaluates alternatives, trade-offs, and recommends an architecture'
		},
		{
			agent: 'implementation_planner',
			title: 'Implementation Planner',
			subtitle: 'Breaks the approved design into phases, tasks, and acceptance criteria'
		}
	];

	const DEFAULT_PROVIDERS: ProviderDescriptor[] = [
		{
			provider_type: 'ollama',
			display_name: 'Ollama',
			category: 'local',
			default_endpoint: 'http://localhost:11434',
			requires_api_key: false,
			supports_discovery: true,
			supports_pull: true,
			default_capabilities: {
				text_generation: true,
				structured_json: true,
				tool_calling: true,
				streaming: true,
				embeddings: true,
				vision: false,
				model_discovery: true
			}
		},
		{
			provider_type: 'llamacpp',
			display_name: 'llama.cpp',
			category: 'local',
			default_endpoint: 'http://localhost:8080',
			requires_api_key: false,
			supports_discovery: true,
			supports_pull: false,
			default_capabilities: {
				text_generation: true,
				structured_json: true,
				tool_calling: false,
				streaming: true,
				embeddings: true,
				vision: false,
				model_discovery: true
			}
		},
		{
			provider_type: 'lmstudio',
			display_name: 'LM Studio',
			category: 'local',
			default_endpoint: 'http://localhost:1234',
			requires_api_key: false,
			supports_discovery: true,
			supports_pull: false,
			default_capabilities: {
				text_generation: true,
				structured_json: true,
				tool_calling: true,
				streaming: true,
				embeddings: true,
				vision: false,
				model_discovery: true
			}
		},
		{
			provider_type: 'vllm',
			display_name: 'vLLM',
			category: 'local',
			default_endpoint: 'http://localhost:8001',
			requires_api_key: false,
			supports_discovery: true,
			supports_pull: false,
			default_capabilities: {
				text_generation: true,
				structured_json: true,
				tool_calling: true,
				streaming: true,
				embeddings: true,
				vision: false,
				model_discovery: true
			}
		},
		{
			provider_type: 'openai',
			display_name: 'OpenAI',
			category: 'cloud',
			default_endpoint: 'https://api.openai.com',
			requires_api_key: true,
			supports_discovery: true,
			supports_pull: false,
			default_capabilities: {
				text_generation: true,
				structured_json: true,
				tool_calling: true,
				streaming: true,
				embeddings: true,
				vision: true,
				model_discovery: true
			}
		},
		{
			provider_type: 'anthropic',
			display_name: 'Anthropic',
			category: 'cloud',
			default_endpoint: 'https://api.anthropic.com',
			requires_api_key: true,
			supports_discovery: true,
			supports_pull: false,
			default_capabilities: {
				text_generation: true,
				structured_json: false,
				tool_calling: true,
				streaming: true,
				embeddings: false,
				vision: true,
				model_discovery: true
			}
		},
		{
			provider_type: 'gemini',
			display_name: 'Google Gemini',
			category: 'cloud',
			default_endpoint: 'https://generativelanguage.googleapis.com',
			requires_api_key: true,
			supports_discovery: true,
			supports_pull: false,
			default_capabilities: {
				text_generation: true,
				structured_json: true,
				tool_calling: true,
				streaming: true,
				embeddings: true,
				vision: true,
				model_discovery: true
			}
		},
		{
			provider_type: 'openai_compatible',
			display_name: 'OpenAI-Compatible',
			category: 'generic',
			default_endpoint: 'http://localhost:8000',
			requires_api_key: false,
			supports_discovery: true,
			supports_pull: false,
			default_capabilities: {
				text_generation: true,
				structured_json: true,
				tool_calling: false,
				streaming: true,
				embeddings: false,
				vision: false,
				model_discovery: true
			}
		}
	];

	let providers = $state<ProviderDescriptor[]>(DEFAULT_PROVIDERS);
	let models = $state<ModelConfiguration[]>([]);
	let assignments = $state<AgentModelAssignment[]>([]);
	let healthMap = $state<Record<string, ModelHealth>>({});
	let discoveredMap = $state<Record<string, string[]>>({});

	let openDialog = $state(false);
	let editingId = $state<string | null>(null);

	let name = $state('');
	let providerType = $state<ProviderType>('ollama');
	let runtimeMode = $state<RuntimeMode>('external');
	let endpoint = $state('http://localhost:11434');
	let modelIdentifier = $state('qwen3:4b');
	let contextWindow = $state(8192);
	let apiKey = $state('');
	let secretRef = $state('');
	let clearApiKey = $state(false);
	let isDefault = $state(false);
	let thinkingMode = $state<'auto' | 'enabled' | 'disabled'>('auto');

	function getThinkingMode(cfg: ModelConfiguration): 'auto' | 'enabled' | 'disabled' {
		const raw = cfg.provider_config?.thinking_mode;
		if (raw === 'enabled' || raw === 'disabled' || raw === 'auto') {
			return raw;
		}
		if (typeof cfg.provider_config?.think === 'boolean') {
			return cfg.provider_config.think ? 'enabled' : 'disabled';
		}
		return 'auto';
	}

	function formatThinkingMode(mode: 'auto' | 'enabled' | 'disabled'): string {
		if (mode === 'enabled') return 'Thinking: Enabled';
		if (mode === 'disabled') return 'Thinking: Disabled';
		return 'Thinking: Auto';
	}

	let error = $state<string | null>(null);
	let busy = $state(false);

	const selectedDescriptor = $derived(
		providers.find((p) => p.provider_type === providerType) ?? null
	);
	const defaultModel = $derived(models.find((m) => m.is_default) ?? null);

	onMount(() => {
		void load();
	});

	function formatLoadError(err: unknown): string {
		return toUserErrorMessage(err, 'Failed to load AI provider settings');
	}

	async function load() {
		error = null;
		try {
			const [providerList, modelList, assignmentList] = await Promise.all([
				appStore.client.listProviders(),
				appStore.client.listModels(),
				appStore.client.listAgentAssignments()
			]);
			providers = providerList;
			models = modelList;
			assignments = assignmentList;
		} catch (err) {
			error = formatLoadError(err);
		}
	}

	function openAddDialog() {
		editingId = null;
		name = '';
		providerType = 'ollama';
		runtimeMode = 'external';
		endpoint = 'http://localhost:11434';
		modelIdentifier = 'qwen3:4b';
		contextWindow = 8192;
		apiKey = '';
		secretRef = '';
		clearApiKey = false;
		isDefault = models.length === 0;
		thinkingMode = 'auto';
		openDialog = true;
	}

	function openEditDialog(cfg: ModelConfiguration) {
		editingId = cfg.id;
		name = cfg.name;
		providerType = cfg.provider_type;
		runtimeMode = cfg.runtime_mode;
		endpoint = cfg.endpoint;
		modelIdentifier = cfg.model_identifier;
		contextWindow = cfg.context_window;
		apiKey = '';
		secretRef = cfg.secret_ref ?? '';
		clearApiKey = false;
		isDefault = cfg.is_default;
		thinkingMode = getThinkingMode(cfg);
		openDialog = true;
	}

	function onProviderTypeChange(nextType: ProviderType) {
		providerType = nextType;
		const desc = providers.find((p) => p.provider_type === nextType);
		if (desc && !editingId) {
			endpoint = desc.default_endpoint;
			if (nextType === 'openai') modelIdentifier = 'gpt-4o-mini';
			else if (nextType === 'anthropic') modelIdentifier = 'claude-3-5-sonnet-latest';
			else if (nextType === 'gemini') modelIdentifier = 'gemini-2.5-flash';
			else if (nextType === 'ollama') modelIdentifier = 'qwen3:4b';
			else modelIdentifier = '';
		}
	}

	async function saveProvider(e: SubmitEvent) {
		e.preventDefault();
		const parsed = modelCreateSchema.safeParse({
			name,
			provider_type: providerType,
			runtime_mode: runtimeMode,
			endpoint,
			model_identifier: modelIdentifier,
			context_window: contextWindow,
			is_default: isDefault,
			api_key: apiKey || undefined,
			secret_ref: secretRef || undefined
		});
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid provider configuration';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		const existingConfig = editingId
			? { ...(models.find((m) => m.id === editingId)?.provider_config ?? {}) }
			: {};
		delete existingConfig.think;
		if (providerType === 'ollama') {
			existingConfig.thinking_mode = thinkingMode;
		} else {
			delete existingConfig.thinking_mode;
		}
		try {
			if (editingId) {
				await appStore.client.updateModel(editingId, {
					name: parsed.data.name,
					provider_type: parsed.data.provider_type,
					runtime_mode: parsed.data.runtime_mode,
					endpoint: parsed.data.endpoint,
					model_identifier: parsed.data.model_identifier,
					context_window: parsed.data.context_window,
					is_default: parsed.data.is_default,
					api_key: apiKey.trim() || undefined,
					secret_ref: secretRef.trim() || undefined,
					clear_api_key: clearApiKey,
					provider_config: existingConfig
				});
				toast.success('Provider configuration updated');
			} else {
				await appStore.client.createModel({
					...parsed.data,
					provider_config: existingConfig
				});
				toast.success('Provider configuration added');
			}
			openDialog = false;
			await load();
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to save provider configuration');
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
			if (h.available_models.length > 0) {
				discoveredMap = { ...discoveredMap, [id]: h.available_models };
			}
			if (h.healthy) {
				toast.success(h.detail);
			} else {
				toast.error(toUserErrorMessage(new Error(h.detail), 'Provider connection failed.'));
			}
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Connection test failed'));
		}
	}

	async function discoverModels(id: string) {
		busy = true;
		try {
			const list = await appStore.client.discoverModels(id);
			discoveredMap = { ...discoveredMap, [id]: list };
			toast.success(`Discovered ${list.length} model(s)`);
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Model discovery failed'));
		} finally {
			busy = false;
		}
	}

	async function selectDiscoveredModel(cfg: ModelConfiguration, modelId: string) {
		if (!modelId || modelId === cfg.model_identifier) return;
		try {
			await appStore.client.updateModel(cfg.id, { model_identifier: modelId });
			await load();
			toast.success(`Selected model '${modelId}' for ${cfg.name}`);
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to update model'));
		}
	}

	async function pull(id: string) {
		busy = true;
		try {
			const h = await appStore.client.pullModel(id);
			healthMap = { ...healthMap, [id]: h };
			toast.success(h.detail);
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Model pull failed'));
		} finally {
			busy = false;
		}
	}

	async function setDefault(id: string) {
		try {
			await appStore.client.updateModel(id, { is_default: true });
			await load();
			toast.success('Default provider updated');
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to set default provider'));
		}
	}

	async function removeProvider(cfg: ModelConfiguration) {
		try {
			await appStore.client.deleteModel(cfg.id);
			await load();
			toast.success(`Removed '${cfg.name}'`);
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to remove provider'));
		}
	}

	function assignedModelFor(agent: AgentName): string {
		return assignments.find((a) => a.agent_name === agent)?.model_config_id ?? '';
	}

	async function onAssignAgent(agent: AgentName, modelConfigId: string) {
		try {
			if (!modelConfigId) {
				await appStore.client.clearAgentAssignment(agent);
				toast.success('Agent reset to global default provider');
			} else {
				await appStore.client.setAgentAssignment(agent, modelConfigId);
				toast.success('Agent model assignment updated');
			}
			await load();
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to update agent assignment'));
		}
	}
</script>

<div class="row" style="justify-content: space-between; margin-bottom: 1rem;">
	<div>
		<h2 style="margin-bottom: 0.2rem;">AI Providers</h2>
		<p class="muted" style="margin: 0;">
			Configure local runtimes, cloud APIs, or OpenAI-compatible endpoints.
		</p>
	</div>
	{#if models.length > 0}
		<Button onclick={openAddDialog}>
			<Plus class="h-4 w-4" />
			Add Provider
		</Button>
	{/if}
</div>

{#if error}
	<div class="card row" style="justify-content: space-between; border-color: var(--danger); margin-bottom: 1rem;">
		<span>{error}</span>
		<Button variant="secondary" size="sm" onclick={() => void load()}>Retry</Button>
	</div>
{/if}

<section class="stack" style="margin-bottom: 1.5rem;">
	{#if models.length === 0}
		<Card class="stack">
			<p class="muted" style="margin: 0;">
				No AI providers configured yet. Document ingestion works without a provider; add one when you are ready to run analyses.
			</p>
			<div>
				<Button onclick={openAddDialog}>
					<Plus class="h-4 w-4" />
					Add Provider
				</Button>
			</div>
		</Card>
	{:else}
		{#each models as m (m.id)}
			<Card class="stack">
				<div class="row" style="justify-content: space-between; align-items: flex-start;">
					<div class="row" style="gap: 0.75rem;">
						<div class="flex h-10 w-10 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--accent)]">
							<ProviderIcon provider={m.provider_type} size={22} />
						</div>
						<div>
							<div class="row" style="gap: 0.5rem;">
								<strong>{m.name}</strong>
								{#if m.is_default}
									<Badge variant="ok">Default</Badge>
								{/if}
								<Badge>{m.provider_type}</Badge>
								{#if m.has_api_key}
									<Badge variant="ok">
										<KeyRound class="mr-1 inline h-3 w-3" />
										Key set
									</Badge>
								{/if}
							</div>
							<div class="muted text-xs" style="margin-top: 0.2rem;">
								<code>{m.model_identifier}</code> · {m.endpoint} · ctx {m.context_window}
							</div>
						</div>
					</div>

					<div class="row">
						<Button variant="secondary" size="sm" onclick={() => checkHealth(m.id)}>
							<Wifi class="h-3.5 w-3.5" />
							Test Connection
						</Button>
						<Button variant="secondary" size="sm" onclick={() => discoverModels(m.id)} disabled={busy}>
							<RefreshCw class="h-3.5 w-3.5" />
							Discover
						</Button>
						{#if m.provider_type === 'ollama'}
							<Button variant="secondary" size="sm" onclick={() => pull(m.id)} disabled={busy}>
								Pull
							</Button>
						{/if}
						{#if !m.is_default}
							<Button variant="secondary" size="sm" onclick={() => setDefault(m.id)}>
								Set Default
							</Button>
						{/if}
						<Button variant="secondary" size="sm" onclick={() => openEditDialog(m)}>
							<Pencil class="h-3.5 w-3.5" />
						</Button>
						<Button variant="secondary" size="sm" onclick={() => removeProvider(m)}>
							<Trash2 class="h-3.5 w-3.5" />
						</Button>
					</div>
				</div>

				<div class="row" style="gap: 0.35rem; flex-wrap: wrap;">
					{#if m.capabilities.structured_json}
						<Badge>Structured JSON</Badge>
					{/if}
					{#if m.capabilities.tool_calling}
						<Badge>Tool Calling</Badge>
					{/if}
					{#if m.capabilities.vision}
						<Badge>Vision</Badge>
					{/if}
					{#if m.capabilities.streaming}
						<Badge>Streaming</Badge>
					{/if}
					{#if m.provider_type === 'ollama'}
						<Badge>{formatThinkingMode(getThinkingMode(m))}</Badge>
					{/if}
				</div>

				{#if (discoveredMap[m.id] ?? []).length > 0}
					<div class="row" style="justify-content: space-between; gap: 0.75rem;">
						<span class="muted text-xs">Available Models ({(discoveredMap[m.id] ?? []).length}):</span>
						<select
							value={m.model_identifier}
							onchange={(e) => selectDiscoveredModel(m, (e.currentTarget as HTMLSelectElement).value)}
							style="max-width: 24rem;"
						>
							{#if !(discoveredMap[m.id] ?? []).includes(m.model_identifier)}
								<option value={m.model_identifier}>{m.model_identifier} (manual)</option>
							{/if}
							{#each discoveredMap[m.id] ?? [] as modelId (modelId)}
								<option value={modelId}>{modelId}</option>
							{/each}
						</select>
					</div>
				{/if}

				{#if healthMap[m.id]}
					<div class="row" style="gap: 0.5rem;">
						<Badge variant={healthMap[m.id].healthy ? 'ok' : 'danger'}>
							{#if healthMap[m.id].healthy}
								<CheckCircle2 class="mr-1 inline h-3 w-3" />
							{/if}
							{healthMap[m.id].healthy ? 'Connected' : (healthMap[m.id].error_kind ?? 'Unavailable')}
						</Badge>
						<span class="muted text-xs">{healthMap[m.id].detail}</span>
					</div>
				{/if}
			</Card>
		{/each}
	{/if}
</section>

{#if models.length > 0}
	<section class="stack">
		<div>
			<h2 style="margin-bottom: 0.2rem;">Agent Model Assignment</h2>
			<p class="muted" style="margin: 0;">
				Global Default:
				<strong>
					{defaultModel ? `${defaultModel.name} (${defaultModel.model_identifier})` : 'None set'}
				</strong>
			</p>
		</div>

		<Card class="stack">
			{#each AGENT_LABELS as item (item.agent)}
				<div class="row" style="justify-content: space-between; gap: 1rem;">
					<div class="row" style="gap: 0.65rem;">
						<Bot class="h-4 w-4 text-teal-400" />
						<div>
							<div class="text-sm font-medium">{item.title}</div>
							<div class="muted text-xs">{item.subtitle}</div>
						</div>
					</div>
					<select
						value={assignedModelFor(item.agent)}
						onchange={(e) => onAssignAgent(item.agent, (e.currentTarget as HTMLSelectElement).value)}
						style="max-width: 22rem;"
						aria-label={`Model for ${item.title}`}
					>
						<option value="">Use Global Default</option>
						{#each models as m (m.id)}
							<option value={m.id}>{m.name} ({m.provider_type} · {m.model_identifier})</option>
						{/each}
					</select>
				</div>
			{/each}
		</Card>
	</section>
{/if}

<Dialog
	bind:open={openDialog}
	title={editingId ? 'Edit AI Provider' : 'Add AI Provider'}
	description="Connect a local inference runtime, cloud API, or OpenAI-compatible endpoint."
	class="max-w-2xl"
>
	<form class="stack" onsubmit={saveProvider}>
		<div>
			<div class="muted text-xs" style="margin-bottom: 0.4rem;">Provider</div>
			<div
				role="tablist"
				aria-label="Provider Type"
				class="grid grid-cols-2 gap-2 sm:grid-cols-4"
			>
				{#each providers as p (p.provider_type)}
					<button
						type="button"
						role="tab"
						aria-selected={providerType === p.provider_type}
						onclick={() => onProviderTypeChange(p.provider_type)}
						class={[
							'flex items-center gap-2 rounded-lg border px-2.5 py-2 text-left text-xs font-medium transition-colors cursor-pointer',
							providerType === p.provider_type
								? 'border-[var(--accent)] bg-[var(--nav-active-bg)] text-[var(--nav-active-text)]'
								: 'border-[var(--border)] bg-[var(--bg)] text-[var(--muted)] hover:bg-[var(--surface-alt)] hover:text-[var(--text)]'
						]}
					>
						<ProviderIcon provider={p.provider_type} size={16} />
						<span class="truncate">{p.display_name}</span>
					</button>
				{/each}
			</div>
		</div>

		<div class="grid-2">
			<label>
				Display Name
				<input bind:value={name} required placeholder="e.g. Local Qwen3 or OpenAI GPT-4o" />
			</label>
			<label>
				Model Identifier (manual or discovered)
				<input bind:value={modelIdentifier} required placeholder="e.g. qwen3:4b, gpt-4o-mini" />
			</label>
		</div>

		<div class="grid-2">
			<label>
				Base URL / API Endpoint
				<input bind:value={endpoint} required placeholder={selectedDescriptor?.default_endpoint ?? 'http://localhost:11434'} />
			</label>
			<label>
				Context Window
				<input type="number" min="512" bind:value={contextWindow} required />
			</label>
		</div>

		<div class="grid-2">
			<label>
				API Key {selectedDescriptor?.requires_api_key ? '(required for cloud)' : '(optional)'}
				<input
					type="password"
					bind:value={apiKey}
					placeholder={editingId ? 'Leave blank to keep existing key' : 'Stored in OS keyring (never logged)'}
				/>
			</label>
			{#if providerType === 'ollama'}
				<label>
					Thinking Mode
					<select bind:value={thinkingMode}>
						<option value="auto">Auto (default — model decides)</option>
						<option value="enabled">Enabled (explicit reasoning)</option>
						<option value="disabled">Disabled (skip reasoning)</option>
					</select>
				</label>
			{/if}
		</div>

		<div class="grid-2">
			<label>
				Secret Reference (containers / env vars)
				<input bind:value={secretRef} placeholder="Optional: e.g. openai_api_key" />
			</label>
			{#if providerType === 'ollama'}
				<label>
					Runtime Mode
					<select bind:value={runtimeMode}>
						<option value="external">External Ollama</option>
						<option value="managed">Managed Ollama</option>
					</select>
				</label>
			{:else}
				<div class="row" style="align-items: flex-end; padding-bottom: 0.45rem;">
					<Switch bind:checked={isDefault} label="Set as global default provider" />
				</div>
			{/if}
		</div>

		{#if providerType === 'ollama'}
			<Switch bind:checked={isDefault} label="Set as global default provider" />
		{/if}

		{#if editingId}
			<Switch bind:checked={clearApiKey} label="Clear stored API key" />
		{/if}

		<div class="row text-xs muted" style="gap: 0.4rem;">
			<ProviderIcon provider="docker" size={14} />
			<span>Docker &amp;</span>
			<ProviderIcon provider="podman" size={14} />
			<span>Podman container runtimes supported via HTTP endpoints</span>
		</div>

		<div class="row" style="justify-content: flex-end;">
			<Button type="button" variant="secondary" onclick={() => (openDialog = false)}>
				Cancel
			</Button>
			<Button type="submit" disabled={busy}>
				{editingId ? 'Save Changes' : 'Save Provider'}
			</Button>
		</div>
	</form>
</Dialog>
