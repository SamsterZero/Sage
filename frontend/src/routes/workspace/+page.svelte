<script lang="ts">
	import {
		Bot,
		CheckCircle2,
		Download,
		FileText,
		FolderKanban,
		GitBranch,
		ListChecks,
		Play,
		Plus,
		RefreshCw,
		Search,
		Upload,
		Workflow
	} from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import ArtifactPanel from '$lib/components/ArtifactPanel.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import Sheet from '$lib/components/ui/Sheet.svelte';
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
			error = err instanceof Error ? err.message : 'Failed to load problem workspace';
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
			error = err instanceof Error ? err.message : 'Failed to load run details';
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
			toast.error(err instanceof Error ? err.message : 'Failed to start analysis');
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
					toast.error(`${file.name}: ${err instanceof Error ? err.message : 'Failed'}`);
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
</script>

{#if !appStore.activeProject}
	<Card class="stack">
		<h1>
			<Workflow class="h-6 w-6 text-teal-400" />
			Problem Workspace
		</h1>
		<p class="muted">No problem selected yet. Start a new problem to begin.</p>
		<div>
			<Button onclick={() => (appStore.newProblemOpen = true)}>
				<Plus class="h-4 w-4" />
				Start a New Problem
			</Button>
		</div>
	</Card>
{:else}
	<div class="row" style="justify-content: space-between;">
		<div>
			<h1>
				<FolderKanban class="h-6 w-6 text-teal-400" />
				{appStore.activeProject.name}
			</h1>
			{#if appStore.activeProject.description}
				<p class="muted" style="margin: 0;">{appStore.activeProject.description}</p>
			{/if}
		</div>
		<div class="row">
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

	{#if error}
		<div class="error-banner">{error}</div>
	{/if}

	<!-- 3-Stage Workflow Stepper -->
	<div class="grid-3">
		<button
			type="button"
			class={[
				'card text-left transition-colors cursor-pointer',
				activeStageTab === 'problem_analysis' ? 'border-teal-500/60 bg-teal-500/10' : ''
			]}
			onclick={() => (activeStageTab = 'problem_analysis')}
		>
			<div class="row" style="justify-content: space-between;">
				<span class="row font-semibold">
					<Bot class="h-4 w-4 text-teal-400" />
					1. Problem Analysis
				</span>
				{#if problemBriefs.length > 0}
					<Badge variant={badgeVariant(problemBriefs[problemBriefs.length - 1].status)}>
						{problemBriefs[problemBriefs.length - 1].status}
					</Badge>
				{/if}
			</div>
			<div class="muted" style="margin-top: 0.35rem;">Problem Brief & clarification questions</div>
		</button>

		<button
			type="button"
			class={[
				'card text-left transition-colors cursor-pointer',
				activeStageTab === 'solution_design' ? 'border-teal-500/60 bg-teal-500/10' : ''
			]}
			onclick={() => (activeStageTab = 'solution_design')}
		>
			<div class="row" style="justify-content: space-between;">
				<span class="row font-semibold">
					<GitBranch class="h-4 w-4 text-teal-400" />
					2. Solution Design
				</span>
				{#if solutionDesigns.length > 0}
					<Badge variant={badgeVariant(solutionDesigns[solutionDesigns.length - 1].status)}>
						{solutionDesigns[solutionDesigns.length - 1].status}
					</Badge>
				{/if}
			</div>
			<div class="muted" style="margin-top: 0.35rem;">Alternatives, trade-offs & recommendation</div>
		</button>

		<button
			type="button"
			class={[
				'card text-left transition-colors cursor-pointer',
				activeStageTab === 'implementation_plan' ? 'border-teal-500/60 bg-teal-500/10' : ''
			]}
			onclick={() => (activeStageTab = 'implementation_plan')}
		>
			<div class="row" style="justify-content: space-between;">
				<span class="row font-semibold">
					<ListChecks class="h-4 w-4 text-teal-400" />
					3. Implementation Plan
				</span>
				{#if implementationPlans.length > 0}
					<Badge variant={badgeVariant(implementationPlans[implementationPlans.length - 1].status)}>
						{implementationPlans[implementationPlans.length - 1].status}
					</Badge>
				{/if}
			</div>
			<div class="muted" style="margin-top: 0.35rem;">Phases, tasks, criteria & export</div>
		</button>
	</div>

	{#if activeRun}
		<Card class="stack">
			<div class="row" style="justify-content: space-between;">
				<div class="row">
					<label style="flex-direction: row; align-items: center; gap: 0.5rem;">
						<span>Run</span>
						<select bind:value={selectedRunId}>
							{#each runs as r (r.id)}
								<option value={r.id}>{r.id.slice(0, 8)} — {r.current_stage} ({r.status})</option>
							{/each}
						</select>
					</label>
					<Badge variant={badgeVariant(activeRun.status)}>{activeRun.status}</Badge>
					{#if activeRun.status === 'completed'}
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
				<div class="error-banner">{activeRun.error_message}</div>
			{/if}

			{#if executions.length > 0}
				<table>
					<thead>
						<tr>
							<th>Agent</th>
							<th>Stage</th>
							<th>Attempt</th>
							<th>Status</th>
							<th>Tokens</th>
							<th>Duration</th>
						</tr>
					</thead>
					<tbody>
						{#each executions as ex (ex.id)}
							<tr>
								<td>{ex.agent_name}</td>
								<td>{ex.stage}</td>
								<td>#{ex.attempt}</td>
								<td><Badge variant={badgeVariant(ex.status)}>{ex.status}</Badge></td>
								<td class="muted">{ex.prompt_tokens ?? '—'} / {ex.completion_tokens ?? '—'}</td>
								<td class="muted">{ex.duration_ms ? `${ex.duration_ms} ms` : '—'}</td>
							</tr>
						{/each}
					</tbody>
				</table>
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
			<label style="flex-direction: row; align-items: center; gap: 0.5rem;">
				<input type="checkbox" bind:checked={autoAdvance} />
				<span>Auto-advance past approval gates</span>
			</label>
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
