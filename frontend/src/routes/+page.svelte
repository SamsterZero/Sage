<script lang="ts">
	import { ArrowRight, Bot, Cpu, FileText, Zap } from '@lucide/svelte';
	import { goto } from '$app/navigation';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import { statusBadgeClass } from '$lib/diff';
	import { toUserErrorMessage } from '$lib/errors';
	import { appStore } from '$lib/state.svelte';
	import type { AgentExecution, AnalysisRun, ModelConfiguration, Source } from '$lib/types';

	let runs = $state<AnalysisRun[]>([]);
	let executions = $state<AgentExecution[]>([]);
	let sources = $state<Source[]>([]);
	let models = $state<ModelConfiguration[]>([]);
	let loadingSummary = $state(false);
	let error = $state<string | null>(null);

	const totalPromptTokens = $derived(
		executions.reduce((sum, e) => sum + (e.prompt_tokens ?? 0), 0)
	);
	const totalCompletionTokens = $derived(
		executions.reduce((sum, e) => sum + (e.completion_tokens ?? 0), 0)
	);
	const totalTokens = $derived(totalPromptTokens + totalCompletionTokens);

	const timedExecutions = $derived(executions.filter((e) => typeof e.duration_ms === 'number'));
	const avgDurationMs = $derived(
		timedExecutions.length > 0
			? Math.round(
					timedExecutions.reduce((sum, e) => sum + (e.duration_ms ?? 0), 0) /
						timedExecutions.length
				)
			: null
	);

	const succeededCount = $derived(executions.filter((e) => e.status === 'succeeded').length);

	const defaultModel = $derived(models.find((m) => m.is_default) ?? models[0] ?? null);
	const latestExecution = $derived(executions.length > 0 ? executions[executions.length - 1] : null);

	const activeModelLabel = $derived.by(() => {
		const snap = latestExecution?.model_snapshot;
		if (snap && typeof snap.model_identifier === 'string') {
			return snap.model_identifier;
		}
		return defaultModel?.model_identifier ?? 'Not configured';
	});

	const activeProviderLabel = $derived.by(() => {
		const snap = latestExecution?.model_snapshot;
		if (snap && typeof snap.provider_type === 'string') {
			const eff = snap.effective_thinking_mode;
			const ctx = snap.context_window;
			const parts = [snap.provider_type];
			if (typeof ctx === 'number') parts.push(`${ctx.toLocaleString()} ctx`);
			if (typeof eff === 'string' && eff !== 'unsupported') parts.push(`thinking: ${eff}`);
			return parts.join(' · ');
		}
		if (defaultModel) {
			return `${defaultModel.provider_type} · ${defaultModel.context_window.toLocaleString()} ctx`;
		}
		return 'Configure in Settings';
	});

	$effect(() => {
		const pid = appStore.activeProject?.id;
		if (!pid) {
			runs = [];
			executions = [];
			sources = [];
			return;
		}
		void loadSummary(pid);
	});

	async function loadSummary(projectId: string) {
		loadingSummary = true;
		error = null;
		try {
			const [fetchedRuns, fetchedSources, fetchedModels] = await Promise.all([
				appStore.client.listAnalyses(projectId),
				appStore.client.listSources(projectId),
				appStore.client.listModels()
			]);
			runs = fetchedRuns;
			sources = fetchedSources;
			models = fetchedModels;

			if (fetchedRuns.length > 0) {
				const perRun = await Promise.all(
					fetchedRuns.map((r) => appStore.client.listExecutions(r.id))
				);
				executions = perRun.flat();
			} else {
				executions = [];
			}
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load dashboard');
		} finally {
			loadingSummary = false;
		}
	}

	async function openProblem(projectId: string) {
		appStore.selectProject(projectId);
		await goto(`/projects/${projectId}`);
	}

	function badgeVariant(status: string): 'default' | 'ok' | 'warn' | 'danger' {
		const cls = statusBadgeClass(status);
		return cls === 'ok' || cls === 'warn' || cls === 'danger' ? cls : 'default';
	}

	function formatStatus(status: string): string {
		if (!status) return status;
		return status.charAt(0).toUpperCase() + status.slice(1);
	}

	function formatDuration(ms: number | null): string {
		if (ms === null) return '—';
		if (ms < 1000) return `${ms} ms`;
		return `${(ms / 1000).toFixed(1)} s`;
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>Dashboard</h1>
</div>

{#if error}
	<div class="error-banner row" style="justify-content: space-between;">
		<span>{error}</span>
		{#if appStore.activeProject}
			<Button
				variant="secondary"
				size="sm"
				onclick={() => appStore.activeProject && void loadSummary(appStore.activeProject.id)}
			>
				Retry
			</Button>
		{/if}
	</div>
{/if}

{#if appStore.loading}
	<Card>
		<p class="muted" style="margin: 0;">Loading problems...</p>
	</Card>
{:else if !appStore.error && appStore.projects.length === 0}
	<Card class="border-teal-500/30 bg-teal-500/10">
		<h2 style="margin-bottom: 0.25rem;">
			Bring a problem and evidence. SAGE helps design the solution.
		</h2>
		<p class="muted" style="margin: 0;">
			Click <strong>New Problem</strong> in the sidebar to describe a problem or upload documents — no manual workspace or project setup required.
		</p>
	</Card>
{:else if appStore.projects.length > 0}
	<div class="grid-2">
		<Card>
			<div class="row muted">
				<FileText class="h-4 w-4 text-teal-400" />
				<span>Evidence Sources</span>
			</div>
			<h2 style="margin-top: 0.4rem;">{loadingSummary ? '—' : sources.length}</h2>
			<a
				class="row muted"
				href={appStore.activeProject ? `/projects/${appStore.activeProject.id}` : '/projects'}
			>
				<span>View or add evidence</span>
				<ArrowRight class="h-3.5 w-3.5" />
			</a>
		</Card>
		<Card>
			<div class="row muted">
				<Bot class="h-4 w-4 text-teal-400" />
				<span>Analysis Runs</span>
			</div>
			<h2 style="margin-top: 0.4rem;">{loadingSummary ? '—' : runs.length}</h2>
			<div class="muted text-xs" style="margin-bottom: 0.35rem;">
				{executions.length > 0
					? `${succeededCount}/${executions.length} stage attempts succeeded`
					: 'No stage attempts yet'}
			</div>
			<a
				class="row muted"
				href={appStore.activeProject ? `/projects/${appStore.activeProject.id}` : '/projects'}
			>
				<span>Review stages & approvals</span>
				<ArrowRight class="h-3.5 w-3.5" />
			</a>
		</Card>
		<Card>
			<div class="row muted">
				<Zap class="h-4 w-4 text-teal-400" />
				<span>Token Usage</span>
			</div>
			<h2 style="margin-top: 0.4rem;">
				{loadingSummary ? '—' : totalTokens.toLocaleString()}
			</h2>
			<div class="muted text-xs">
				Prompt: {totalPromptTokens.toLocaleString()} · Completion: {totalCompletionTokens.toLocaleString()}
			</div>
		</Card>
		<Card>
			<div class="row muted">
				<Cpu class="h-4 w-4 text-teal-400" />
				<span>AI Model &amp; Latency</span>
			</div>
			<h2 style="margin-top: 0.4rem; font-size: 1.15rem;">{activeModelLabel}</h2>
			<div class="muted text-xs" style="margin-bottom: 0.25rem;">
				{activeProviderLabel}
			</div>
			<div class="muted text-xs">
				Avg stage duration: {formatDuration(avgDurationMs)}
			</div>
		</Card>
	</div>

	{#if executions.length > 0}
		<section class="stack">
			<div class="row" style="justify-content: space-between;">
				<h2>Model Execution Telemetry</h2>
				<a class="muted" href="/settings">AI Providers →</a>
			</div>
			<table>
				<thead>
					<tr>
						<th>Stage</th>
						<th>Model</th>
						<th>Provider</th>
						<th>Thinking</th>
						<th>Prompt</th>
						<th>Completion</th>
						<th>Duration</th>
						<th>Status</th>
					</tr>
				</thead>
				<tbody>
					{#each executions.slice(-8).reverse() as ex (ex.id)}
						<tr>
							<td>{ex.stage} (#{ex.attempt})</td>
							<td><code>{String(ex.model_snapshot?.model_identifier ?? '—')}</code></td>
							<td class="muted">{String(ex.model_snapshot?.provider_type ?? '—')}</td>
							<td class="muted">{String(ex.model_snapshot?.effective_thinking_mode ?? '—')}</td>
							<td>{ex.prompt_tokens !== null ? ex.prompt_tokens.toLocaleString() : '—'}</td>
							<td>{ex.completion_tokens !== null ? ex.completion_tokens.toLocaleString() : '—'}</td>
							<td>{formatDuration(ex.duration_ms)}</td>
							<td><Badge variant={badgeVariant(ex.status)}>{formatStatus(ex.status)}</Badge></td>
						</tr>
					{/each}
				</tbody>
			</table>
		</section>
	{/if}

	<section class="stack">
		<div class="row" style="justify-content: space-between;">
			<h2>Recent Problems</h2>
			<a class="muted" href="/projects">Manage all →</a>
		</div>
		<table>
			<thead>
				<tr>
					<th>Problem</th>
					<th>Status</th>
					<th></th>
				</tr>
			</thead>
			<tbody>
				{#each appStore.projects as p (p.id)}
					<tr
						class="cursor-pointer transition-colors hover:bg-[var(--surface-alt)]"
						onclick={() => void openProblem(p.id)}
					>
						<td>
							<strong>{p.name}</strong>
							{#if p.description}
								<div class="muted line-clamp-2">{p.description}</div>
							{/if}
						</td>
						<td>
							<Badge variant={badgeVariant(p.status)}>{formatStatus(p.status)}</Badge>
						</td>
						<td class="text-right">
							<Button
								variant="secondary"
								size="sm"
								class="whitespace-nowrap"
								onclick={(e) => {
									e.stopPropagation();
									void openProblem(p.id);
								}}
							>
								Open Workspace
								<ArrowRight class="h-3.5 w-3.5" />
							</Button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</section>
{/if}
