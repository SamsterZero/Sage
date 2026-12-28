<script lang="ts">
	import {
		Bot,
		CheckCircle2,
		ChevronLeft,
		Download,
		FileText,
		GitBranch,
		ListChecks,
		Lock,
		Play,
		RefreshCw,
		Search,
		Upload
	} from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import ArtifactPanel from '$lib/components/ArtifactPanel.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import Switch from '$lib/components/ui/Switch.svelte';
	import Sheet from '$lib/components/ui/Sheet.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { statusBadgeClass } from '$lib/diff';
	import { manualSourceSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type {
		AgentArtifact,
		AgentExecution,
		AnalysisRun,
		AnalysisStage,
		Approval,
		ApprovalStatus,
		ModelConfiguration,
		Source,
		SourceSearchHit
	} from '$lib/types';

	let runs = $state<AnalysisRun[]>([]);
	let models = $state<ModelConfiguration[]>([]);
	let sources = $state<Source[]>([]);
	let selectedRunId = $state('');
	let activeStageTab = $state<'problem_analysis' | 'solution_design' | 'implementation_plan'>(
		'problem_analysis'
	);
	let executions = $state<AgentExecution[]>([]);
	let artifacts = $state<AgentArtifact[]>([]);
	let approvals = $state<Approval[]>([]);
	let showFullDesc = $state(false);

	$effect(() => {
		const routeId = page.params.id;
		if (routeId && appStore.selectedProjectId !== routeId) {
			appStore.selectProject(routeId);
		}
	});

	// Contextual dialogs & drawers
	let openEvidenceDrawer = $state(false);
	let openStartRunDialog = $state(false);
	let modelConfigId = $state('');
	let autoAdvance = $state(false);

	// Unified evidence drawer state
	let manualTitle = $state('Additional Context');
	let manualContent = $state('');
	let pendingFiles = $state<File[]>([]);
	let dragging = $state(false);
	let searchQuery = $state('');
	let searchHits = $state<SourceSearchHit[]>([]);
	let busy = $state(false);
	let error = $state<string | null>(null);

	const activeRun = $derived(runs.find((r) => r.id === selectedRunId) ?? runs[0]);

	const problemBriefs = $derived(artifacts.filter((a) => a.artifact_type === 'problem_brief'));
	const solutionDesigns = $derived(artifacts.filter((a) => a.artifact_type === 'solution_design'));
	const implementationPlans = $derived(
		artifacts.filter((a) => a.artifact_type === 'implementation_plan')
	);

	const latestDesign = $derived(solutionDesigns[solutionDesigns.length - 1]);
	const recommendedApproach = $derived(
		latestDesign?.content?.recommended_approach as Record<string, unknown> | undefined
	);
	const alternativeApproaches = $derived(
		(latestDesign?.content?.alternative_approaches as Record<string, unknown>[] | undefined) ?? []
	);
	const latestPlan = $derived(implementationPlans[implementationPlans.length - 1]);

	$effect(() => {
		const pid = appStore.activeProject?.id;
		if (!pid) {
			runs = [];
			sources = [];
			executions = [];
			artifacts = [];
			approvals = [];
			return;
		}
		void loadProjectData(pid);
	});

	$effect(() => {
		if (!activeRun) {
			executions = [];
			artifacts = [];
			approvals = [];
			return;
		}
		if (
			activeRun.current_stage === 'problem_analysis' ||
			activeRun.current_stage === 'solution_design' ||
			activeRun.current_stage === 'implementation_plan'
		) {
			activeStageTab = activeRun.current_stage;
		}
		void loadRunDetails(activeRun.id);
	});

	$effect(() => {
		const runId = activeRun?.id;
		const runStatus = activeRun?.status;
		if (!runId || (runStatus !== 'queued' && runStatus !== 'running')) {
			return;
		}
		const controller = new AbortController();
		let lastStatus: string = runStatus;
		void appStore.client.streamAnalysis(runId, {
			signal: controller.signal,
			onSnapshot: (snap) => {
				runs = runs.map((r) => (r.id === snap.run.id ? snap.run : r));
				executions = snap.executions;
				artifacts = snap.artifacts;
				approvals = snap.approvals;
				if (lastStatus !== snap.run.status) {
					lastStatus = snap.run.status;
					if (snap.run.status === 'awaiting_approval') {
						toast.success('Stage ready for your review');
					} else if (snap.run.status === 'completed') {
						toast.success('Analysis completed');
					} else if (snap.run.status === 'failed') {
						toast.error('Analysis run failed');
					}
				}
			}
		});
		return () => {
			controller.abort();
		};
	});

	async function loadProjectData(projectId: string) {
		error = null;
		try {
			[runs, sources, models] = await Promise.all([
				appStore.client.listAnalyses(projectId),
				appStore.client.listSources(projectId),
				appStore.client.listModels()
			]);
			if (runs.length > 0 && !runs.some((r) => r.id === selectedRunId)) {
				selectedRunId = runs[0].id;
			}
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load problem workspace');
		}
	}

	async function loadRunDetails(runId: string) {
		try {
			[executions, artifacts, approvals] = await Promise.all([
				appStore.client.listExecutions(runId),
				appStore.client.listRunArtifacts(runId),
				appStore.client.listRunApprovals(runId)
			]);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load run details');
		}
	}

	async function retryFailedRun() {
		const pid = appStore.activeProject?.id;
		if (!pid || !activeRun) return;
		busy = true;
		try {
			const retried = await appStore.client.retryAnalysis(activeRun.id);
			selectedRunId = retried.id;
			await loadProjectData(pid);
			toast.success('Retrying run from current stage');
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to retry analysis'));
		} finally {
			busy = false;
		}
	}

	async function startNewRun(e: SubmitEvent) {
		e.preventDefault();
		const pid = appStore.activeProject?.id;
		if (!pid) return;
		busy = true;
		try {
			const run = await appStore.client.startAnalysis(pid, {
				model_config_id: modelConfigId || null,
				auto_advance: autoAdvance
			});
			selectedRunId = run.id;
			openStartRunDialog = false;
			await loadProjectData(pid);
			toast.success('Analysis run queued');
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to start analysis'));
		} finally {
			busy = false;
		}
	}

	async function handleRevise(artifactId: string, content: Record<string, unknown>) {
		await appStore.client.reviseArtifact(artifactId, content);
		if (activeRun) await loadRunDetails(activeRun.id);
	}

	async function handleDecide(
		approvalId: string,
		decision: ApprovalStatus,
		notes: string,
		answers: Record<string, string>
	) {
		await appStore.client.decideApproval(approvalId, {
			decision,
			reviewer_notes: notes || undefined,
			clarification_answers: answers
		});
		if (appStore.activeProject) await loadProjectData(appStore.activeProject.id);
		if (activeRun) await loadRunDetails(activeRun.id);
	}

	async function rollback(stage: AnalysisStage) {
		if (!activeRun) return;
		await appStore.client.rollbackAnalysis(activeRun.id, stage);
		if (appStore.activeProject) await loadProjectData(appStore.activeProject.id);
		toast.success(`Rolled back to ${stage}`);
	}

	async function cancelRun() {
		if (!activeRun) return;
		await appStore.client.cancelAnalysis(activeRun.id);
		if (appStore.activeProject) await loadProjectData(appStore.activeProject.id);
		toast.success('Analysis run cancelled');
	}

	function formatThinkingSnapshot(snapshot: Record<string, unknown>): string {
		const eff = snapshot?.effective_thinking_mode;
		const cfg = snapshot?.thinking_mode;
		if (typeof eff === 'string' && eff.length > 0) {
			if (eff === 'enabled') return 'Enabled';
			if (eff === 'disabled') return 'Disabled';
			if (eff === 'default') return 'Auto (default)';
			if (eff === 'unsupported') return 'Provider default (N/A)';
			return eff;
		}
		if (typeof cfg === 'string' && cfg.length > 0) {
			return cfg.charAt(0).toUpperCase() + cfg.slice(1);
		}
		return '—';
	}

	async function ingestEvidence() {
		const pid = appStore.activeProject?.id;
		if (!pid) return;
		if (!manualContent.trim() && pendingFiles.length === 0) {
			toast.error('Enter text or select files to ingest');
			return;
		}
		busy = true;
		try {
			if (manualContent.trim()) {
				const parsed = manualSourceSchema.safeParse({
					name: manualTitle,
					content: manualContent
				});
				if (!parsed.success) {
					toast.error(parsed.error.issues[0]?.message ?? 'Invalid description');
					return;
				}
				await appStore.client.ingestManualSource(pid, parsed.data);
				manualContent = '';
				toast.success('Description added');
			}
			for (const file of pendingFiles) {
				try {
					await appStore.client.uploadSourceFile(pid, file);
					toast.success(`Ingested ${file.name}`);
				} catch (err) {
					toast.error(`${file.name}: ${toUserErrorMessage(err, 'Upload failed')}`);
				}
			}
			pendingFiles = [];
			await loadProjectData(pid);
		} finally {
			busy = false;
		}
	}

	async function runEvidenceSearch(e: SubmitEvent) {
		e.preventDefault();
		const pid = appStore.activeProject?.id;
		if (!pid || !searchQuery.trim()) return;
		searchHits = await appStore.client.searchSources(pid, searchQuery.trim());
	}

	function exportPlanJson() {
		if (!latestPlan) return;
		const blob = new Blob([JSON.stringify(latestPlan.content, null, 2)], {
			type: 'application/json'
		});
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = `implementation-plan-v${latestPlan.version}.json`;
		a.click();
		URL.revokeObjectURL(url);
	}

	function badgeVariant(status: string): 'default' | 'ok' | 'warn' | 'danger' {
		const cls = statusBadgeClass(status);
		return cls === 'ok' || cls === 'warn' || cls === 'danger' ? cls : 'default';
	}
	const STAGE_LABELS: Record<string, string> = {
		problem_analysis: 'Problem Analysis',
		solution_design: 'Solution Design',
		implementation_plan: 'Implementation Plan',
		final_review: 'Final Review'
	};

	const AGENT_LABELS: Record<string, string> = {
		problem_analyst: 'Problem Analyst',
		solution_architect: 'Solution Architect',
		implementation_planner: 'Implementation Planner'
	};

	function formatStage(stage: string): string {
		return STAGE_LABELS[stage] ?? stage;
	}

	function formatAgent(agent: string): string {
		return AGENT_LABELS[agent] ?? agent;
	}

	function formatStatus(status: string): string {
		if (!status) return status;
		return status.charAt(0).toUpperCase() + status.slice(1).replaceAll('_', ' ');
	}

	function formatRunLabel(r: AnalysisRun): string {
		const ts = r.created_at
			? new Date(r.created_at).toLocaleString([], {
					month: 'short',
					day: 'numeric',
					hour: '2-digit',
					minute: '2-digit'
				})
			: '';
		return `${r.id.slice(0, 8)}${ts ? ` · ${ts}` : ''} — ${formatStage(r.current_stage)}`;
	}

	const showAttemptStageCol = $derived(new Set(executions.map((e) => e.stage)).size > 1);

	function isTimeoutError(msg: string): boolean {
		return /timed?\s*out|timeout/i.test(msg);
	}

	function isConnectionError(msg: string): boolean {
		return !isTimeoutError(msg) && /connect|refused|unreachable|failed to query|errno/i.test(msg);
	}

	const solutionStageLocked = $derived(
		solutionDesigns.length === 0 &&
			!problemBriefs.some((b) => b.status === 'approved') &&
			activeRun?.current_stage !== 'solution_design' &&
			activeRun?.current_stage !== 'implementation_plan' &&
			activeRun?.current_stage !== 'final_review'
	);

	const planStageLocked = $derived(
		implementationPlans.length === 0 &&
			!solutionDesigns.some((d) => d.status === 'approved') &&
			activeRun?.current_stage !== 'implementation_plan' &&
			activeRun?.current_stage !== 'final_review'
	);

	function goBack() {
		if (typeof window !== 'undefined' && window.history.length > 1) {
			window.history.back();
		} else {
			void goto('/projects');
		}
	}
</script>

{#if !appStore.activeProject}
	<Card class="stack">
		<h1>
			<button
				type="button"
				class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-slate-700 bg-slate-900 text-slate-200 transition-colors hover:bg-slate-800 cursor-pointer"
				aria-label="Back"
				onclick={goBack}
			>
				<ChevronLeft class="h-4 w-4" />
			</button>
			Problem Workspace
		</h1>
		<p class="muted" style="margin: 0;">
			No problem selected yet. Select a project from Projects or Dashboard to begin.
		</p>
	</Card>
{:else}
	<div class="stack" style="gap: 0.4rem;">
		<div class="row" style="justify-content: space-between; align-items: center; gap: 1rem;">
			<h1 class="min-w-0 flex-1" style="margin: 0;">
				<button
					type="button"
					class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface-alt)] text-[var(--text)] transition-colors hover:bg-[var(--border)] cursor-pointer"
					aria-label="Back"
					onclick={goBack}
				>
					<ChevronLeft class="h-4 w-4" />
				</button>
				<span class="truncate">{appStore.activeProject.name}</span>
			</h1>
			<div class="row shrink-0" style="flex-wrap: nowrap;">
				<Button variant="secondary" size="sm" onclick={() => (openEvidenceDrawer = true)}>
					<FileText class="h-4 w-4" />
					Evidence ({sources.length})
				</Button>
				<Button size="sm" onclick={() => (openStartRunDialog = true)}>
					<Play class="h-4 w-4" />
					New Run
				</Button>
			</div>
		</div>
		{#if appStore.activeProject.description}
			<div class="w-full">
				<p
					class={['muted w-full', !showFullDesc && 'line-clamp-2']}
					style="margin: 0;"
				>
					{appStore.activeProject.description}
				</p>
				{#if appStore.activeProject.description.length > 140}
					<button
						type="button"
						class="show-more-btn"
						onclick={() => (showFullDesc = !showFullDesc)}
					>
						{showFullDesc ? 'Show less' : 'Show more'}
					</button>
				{/if}
			</div>
		{/if}
	</div>

	{#if error}
		<div class="error-banner">{error}</div>
	{/if}

	<!-- 3-Stage Workflow Stepper -->
	<div class="stage-stepper">
		<button
			type="button"
			class={[
				'stage-node',
				activeStageTab === 'problem_analysis' && 'selected',
				problemBriefs.length > 0 && `status-${badgeVariant(problemBriefs[problemBriefs.length - 1].status)}`
			]}
			onclick={() => (activeStageTab = 'problem_analysis')}
		>
			<span class="stage-node-top">Problem Analysis</span>
			<span class="stage-node-icon">
				<Bot class="h-5 w-5" />
			</span>
		</button>

		<div class="stage-connector" aria-hidden="true"></div>

		<button
			type="button"
			class={[
				'stage-node',
				activeStageTab === 'solution_design' && 'selected',
				solutionStageLocked && 'locked',
				solutionDesigns.length > 0 &&
					`status-${badgeVariant(solutionDesigns[solutionDesigns.length - 1].status)}`
			]}
			onclick={() => (activeStageTab = 'solution_design')}
		>
			<span class="stage-node-top">Solution Design</span>
			<span class="stage-node-icon">
				{#if solutionStageLocked}
					<Lock class="h-4 w-4" />
				{:else}
					<GitBranch class="h-5 w-5" />
				{/if}
			</span>
		</button>

		<div class="stage-connector" aria-hidden="true"></div>

		<button
			type="button"
			class={[
				'stage-node',
				activeStageTab === 'implementation_plan' && 'selected',
				planStageLocked && 'locked',
				implementationPlans.length > 0 &&
					`status-${badgeVariant(implementationPlans[implementationPlans.length - 1].status)}`
			]}
			onclick={() => (activeStageTab = 'implementation_plan')}
		>
			<span class="stage-node-top">Implementation Plan</span>
			<span class="stage-node-icon">
				{#if planStageLocked}
					<Lock class="h-4 w-4" />
				{:else}
					<ListChecks class="h-5 w-5" />
				{/if}
			</span>
		</button>
	</div>

	{#if activeRun}
		<Card class="stack">
			<div class="row" style="justify-content: space-between;">
				<div class="row">
					{#if runs.length === 1}
						<span class="text-sm font-medium text-slate-200">
							Run {formatRunLabel(runs[0])}
						</span>
					{:else}
						<label style="flex-direction: row; align-items: center; gap: 0.5rem;">
							<span>Run</span>
							<select bind:value={selectedRunId} class="run-select">
								{#each runs as r (r.id)}
									<option value={r.id}>{formatRunLabel(r)}</option>
								{/each}
							</select>
						</label>
					{/if}
					<Badge variant={badgeVariant(activeRun.status)}>{formatStatus(activeRun.status)}</Badge>
					{#if activeRun.status === 'queued' || activeRun.status === 'running'}
						<span class="row text-xs text-teal-400" title="Streaming live updates">
							<span class="inline-block h-2 w-2 rounded-full bg-teal-400 animate-pulse"></span>
							Live
						</span>
					{:else if activeRun.status === 'completed'}
						<span class="row text-xs text-emerald-400">
							<CheckCircle2 class="h-4 w-4" />
							Completed
						</span>
					{/if}
				</div>
				<div class="row">
					<Button variant="secondary" size="sm" onclick={() => loadRunDetails(activeRun.id)}>
						<RefreshCw class="h-3.5 w-3.5" />
						Refresh
					</Button>
					{#if activeRun.status !== 'completed' && activeRun.status !== 'cancelled' && activeRun.status !== 'failed'}
						<Button variant="destructive" size="sm" onclick={cancelRun}>Cancel</Button>
					{/if}
					{#if activeRun.current_stage !== 'problem_analysis'}
						<Button variant="secondary" size="sm" onclick={() => rollback('problem_analysis')}>
							Rollback to Stage 1
						</Button>
					{/if}
				</div>
			</div>

			{#if activeRun.error_message}
				<div class="error-banner stack" style="gap: 0.45rem;">
					<div class="row" style="justify-content: space-between;">
						<strong>
							{isTimeoutError(activeRun.error_message)
								? 'Model response timed out'
								: isConnectionError(activeRun.error_message)
									? "Couldn't connect to the model"
									: 'Run failed'}
						</strong>
						<div class="row" style="gap: 0.75rem;">
							<Button variant="secondary" size="sm" onclick={retryFailedRun} disabled={busy}>
								Retry Run
							</Button>
							<a href="/settings" class="text-xs font-medium text-[var(--accent)] underline">
								AI Providers →
							</a>
						</div>
					</div>
					<details class="text-xs">
						<summary class="cursor-pointer opacity-80 hover:opacity-100">Details</summary>
						<p class="mt-1.5 break-all font-mono text-[11px] opacity-90" style="margin-bottom: 0;">
							{activeRun.error_message}
						</p>
					</details>
				</div>
			{/if}

			{#if executions.length > 0}
				<details>
					<summary class="cursor-pointer text-xs font-medium text-slate-300 hover:text-slate-100">
						{executions.length} {executions.length === 1 ? 'attempt' : 'attempts'}
					</summary>
					<table class="mt-2">
						<thead>
							<tr>
								<th>Agent</th>
								{#if showAttemptStageCol}
									<th>Stage</th>
								{/if}
								<th>Attempt</th>
								<th>Thinking</th>
								<th>Tokens</th>
								<th>Duration</th>
							</tr>
						</thead>
						<tbody>
							{#each executions as ex (ex.id)}
								<tr>
									<td>{formatAgent(ex.agent_name)}</td>
									{#if showAttemptStageCol}
										<td>{formatStage(ex.stage)}</td>
									{/if}
									<td>#{ex.attempt}</td>
									<td class="muted">{formatThinkingSnapshot(ex.model_snapshot)}</td>
									<td class="muted">{ex.prompt_tokens ?? '—'} / {ex.completion_tokens ?? '—'}</td>
									<td class="muted">{ex.duration_ms ? `${ex.duration_ms} ms` : '—'}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</details>
			{:else}
				<p class="muted" style="margin: 0;">
					Queued for <code>sage-worker</code>. Refresh once the worker processes this stage.
				</p>
			{/if}
		</Card>
	{:else}
		<Card class="row justify-between">
			<p class="muted" style="margin: 0;">No analysis runs yet for this problem.</p>
			<Button size="sm" onclick={() => (openStartRunDialog = true)}>
				<Play class="h-4 w-4" />
				Start Analysis
			</Button>
		</Card>
	{/if}

	{#if activeStageTab === 'problem_analysis'}
		<ArtifactPanel
			title="Problem Brief"
			artifacts={problemBriefs}
			{approvals}
			onRevise={handleRevise}
			onDecide={handleDecide}
		/>
	{:else if activeStageTab === 'solution_design'}
		{#if recommendedApproach}
			<Card class="stack">
				<h2>Solution Comparison</h2>
				<div class="grid-2">
					<div class="card" style="background: var(--bg); border-color: var(--ok);">
						<Badge variant="ok">Recommended</Badge>
						<h3 style="margin-top: 0.4rem;">{recommendedApproach.name}</h3>
						<div class="muted">
							Category: {recommendedApproach.category} · Cost: {recommendedApproach.estimated_cost_tier}
						</div>
						<p>{recommendedApproach.summary}</p>
					</div>
					{#each alternativeApproaches as alt (String(alt.id ?? alt.name))}
						<div class="card" style="background: var(--bg);">
							<Badge>Alternative</Badge>
							<h3 style="margin-top: 0.4rem;">{alt.name}</h3>
							<div class="muted">Category: {alt.category} · Cost: {alt.estimated_cost_tier}</div>
							<p>{alt.summary}</p>
						</div>
					{/each}
				</div>
			</Card>
		{/if}
		<ArtifactPanel
			title="Solution Design"
			artifacts={solutionDesigns}
			{approvals}
			onRevise={handleRevise}
			onDecide={handleDecide}
		/>
	{:else}
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" size="sm" onclick={exportPlanJson} disabled={!latestPlan}>
				<Download class="h-4 w-4" />
				Export Implementation Plan (JSON)
			</Button>
		</div>
		<ArtifactPanel
			title="Implementation Plan"
			artifacts={implementationPlans}
			{approvals}
			onRevise={handleRevise}
			onDecide={handleDecide}
		/>
	{/if}

	<Dialog
		bind:open={openStartRunDialog}
		title="Start Analysis Run"
		description="Queue a new run for this problem."
	>
		<form class="stack" onsubmit={startNewRun}>
			<label>
				Model Configuration
				<select bind:value={modelConfigId}>
					<option value="">Default Model</option>
					{#each models as m (m.id)}
						<option value={m.id}>{m.name} ({m.model_identifier})</option>
					{/each}
				</select>
			</label>
			<Switch bind:checked={autoAdvance} label="Auto-advance past approval gates" />
			<div class="row" style="justify-content: flex-end;">
				<Button variant="secondary" onclick={() => (openStartRunDialog = false)}>Cancel</Button>
				<button type="submit" disabled={busy}>Queue Run</button>
			</div>
		</form>
	</Dialog>

	<Sheet
		bind:open={openEvidenceDrawer}
		title="Project Evidence & Search"
		description="Search ingested chunks or add additional supporting context."
	>
		<div class="stack">
			<form class="row" onsubmit={runEvidenceSearch}>
				<input
					style="flex: 1;"
					type="text"
					bind:value={searchQuery}
					placeholder="Search evidence (FTS5)..."
				/>
				<button type="submit">
					<Search class="h-4 w-4" />
					Search
				</button>
			</form>

			{#if searchHits.length > 0}
				<div class="stack">
					{#each searchHits as hit (hit.chunk.id)}
						<div class="card" style="background: var(--bg); padding: 0.75rem;">
							<div class="row">
								<Badge>{hit.source_name}</Badge>
								<span class="muted">chunk #{hit.chunk.chunk_index}</span>
							</div>
							<p style="margin: 0.35rem 0 0; font-size: 0.86rem;">{hit.chunk.content}</p>
						</div>
					{/each}
				</div>
			{/if}

			<div class="card stack" style="background: var(--bg);">
				<h3>Add More Evidence</h3>
				<label>
					Title
					<input type="text" bind:value={manualTitle} />
				</label>
				<label>
					Notes (optional)
					<textarea bind:value={manualContent} placeholder="Additional problem context..."></textarea>
				</label>
				<section
					aria-label="Evidence drop zone"
					ondragover={(e) => {
						e.preventDefault();
						dragging = true;
					}}
					ondragleave={() => (dragging = false)}
					ondrop={(e) => {
						e.preventDefault();
						dragging = false;
						if (e.dataTransfer?.files) {
							pendingFiles = [...pendingFiles, ...Array.from(e.dataTransfer.files)];
						}
					}}
					class={[
						'rounded-lg border-2 border-dashed p-4 text-center text-xs',
						dragging ? 'border-teal-400 bg-teal-500/10' : 'border-slate-700'
					]}
				>
					<Upload class="mx-auto mb-1 h-5 w-5 text-teal-400" />
					Drop PDF, DOCX, MD, JSON, or TXT files ({pendingFiles.length} selected)
				</section>
				<Button onclick={ingestEvidence} disabled={busy}>Ingest Evidence</Button>
			</div>

			<div>
				<h3>Ingested Sources ({sources.length})</h3>
				<div class="stack">
					{#each sources as s (s.id)}
						<div class="row" style="justify-content: space-between; padding: 0.4rem 0; border-bottom: 1px solid var(--border);">
							<span>{s.name}</span>
							<Badge variant={badgeVariant(s.processing_status)}>{s.source_type}</Badge>
						</div>
					{/each}
				</div>
			</div>
		</div>
	</Sheet>
{/if}

<style>
	.stage-stepper {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		padding: 0.35rem 0;
	}

	.stage-connector {
		flex: 1;
		max-width: 6rem;
		height: 1px;
		background: var(--border);
	}

	.stage-node {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.4rem;
		padding: 0.5rem 0.9rem;
		border: 1px solid transparent;
		border-radius: 0.65rem;
		background: transparent;
		color: var(--text);
		cursor: pointer;
		transition:
			border-color 0.15s,
			background-color 0.15s;
	}

	.stage-node:hover {
		background: var(--surface-alt);
	}

	.stage-node.selected {
		border-color: var(--accent);
		background: rgba(20, 184, 166, 0.1);
	}

	.stage-node.locked {
		opacity: 0.6;
	}

	.stage-node-top {
		font-size: 0.82rem;
		font-weight: 600;
		white-space: nowrap;
	}

	.stage-node-icon {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 2.5rem;
		height: 2.5rem;
		border-radius: 9999px;
		border: 1px solid var(--border);
		background: var(--surface);
		color: var(--accent);
	}

	.stage-node.selected .stage-node-icon {
		border-color: var(--accent);
		background: rgba(20, 184, 166, 0.18);
	}

	.stage-node.locked .stage-node-icon {
		color: var(--muted);
	}

	.stage-node.status-ok .stage-node-icon {
		border-color: #10b981;
		background: rgba(16, 185, 129, 0.14);
		color: #34d399;
	}

	.stage-node.status-warn .stage-node-icon {
		border-color: #f59e0b;
		background: rgba(245, 158, 11, 0.14);
		color: #fbbf24;
	}

	.stage-node.status-danger .stage-node-icon {
		border-color: #f43f5e;
		background: rgba(244, 63, 94, 0.14);
		color: #fb7185;
	}

	.run-select {
		color-scheme: dark;
	}

	.show-more-btn {
		margin-top: 0.25rem;
		margin-left: -0.35rem;
		background: transparent;
		border: none;
		padding: 0.15rem 0.35rem;
		border-radius: 6px;
		color: #2dd4bf;
		font-size: 0.78rem;
		font-weight: 500;
		cursor: pointer;
	}

	.show-more-btn:hover {
		color: #5eead4;
	}

	.show-more-btn:focus {
		outline: none;
	}

	.show-more-btn:focus-visible {
		outline: 2px solid #2dd4bf;
		outline-offset: 2px;
	}
</style>
