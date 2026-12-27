<script lang="ts">
	import { Bot, Play } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import ArtifactPanel from '$lib/components/ArtifactPanel.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import Switch from '$lib/components/ui/Switch.svelte';
	import { statusBadgeClass } from '$lib/diff';
	import { formatRunErrorMessage, toUserErrorMessage } from '$lib/errors';
	import { appStore } from '$lib/state.svelte';
	import type {
		AgentArtifact,
		AgentExecution,
		AnalysisRun,
		AnalysisStage,
		Approval,
		ApprovalStatus,
		ModelConfiguration
	} from '$lib/types';

	let runs = $state<AnalysisRun[]>([]);
	let models = $state<ModelConfiguration[]>([]);
	let selectedRunId = $state('');
	let executions = $state<AgentExecution[]>([]);
	let artifacts = $state<AgentArtifact[]>([]);
	let approvals = $state<Approval[]>([]);
	let modelConfigId = $state('');
	let autoAdvance = $state(false);
	let openStartDialog = $state(false);
	let error = $state<string | null>(null);
	let busy = $state(false);

	const activeRun = $derived(runs.find((r) => r.id === selectedRunId) ?? runs[0]);
	const problemBriefs = $derived(artifacts.filter((a) => a.artifact_type === 'problem_brief'));

	$effect(() => {
		const pid = appStore.activeProject?.id;
		if (!pid) {
			runs = [];
			executions = [];
			artifacts = [];
			approvals = [];
			return;
		}
		void loadProjectRuns(pid);
	});

	$effect(() => {
		if (!activeRun) {
			executions = [];
			artifacts = [];
			approvals = [];
			return;
		}
		void loadRunDetails(activeRun.id);
	});

	async function loadProjectRuns(projectId: string) {
		error = null;
		try {
			[runs, models] = await Promise.all([
				appStore.client.listAnalyses(projectId),
				appStore.client.listModels()
			]);
			if (!selectedRunId && runs.length > 0) {
				selectedRunId = runs[0].id;
			}
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load analyses');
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

	async function startRun(e: SubmitEvent) {
		e.preventDefault();
		const pid = appStore.activeProject?.id;
		if (!pid) return;
		busy = true;
		error = null;
		try {
			const run = await appStore.client.startAnalysis(pid, {
				model_config_id: modelConfigId || null,
				auto_advance: autoAdvance
			});
			selectedRunId = run.id;
			openStartDialog = false;
			await loadProjectRuns(pid);
			toast.success('Analysis run queued');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to start analysis');
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function cancelRun() {
		if (!activeRun) return;
		await appStore.client.cancelAnalysis(activeRun.id);
		if (appStore.activeProject) await loadProjectRuns(appStore.activeProject.id);
		toast.success('Analysis run cancelled');
	}

	async function rollback(stage: AnalysisStage) {
		if (!activeRun) return;
		await appStore.client.rollbackAnalysis(activeRun.id, stage);
		if (appStore.activeProject) await loadProjectRuns(appStore.activeProject.id);
		toast.success(`Rolled back to ${stage}`);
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
		if (appStore.activeProject) await loadProjectRuns(appStore.activeProject.id);
		if (activeRun) await loadRunDetails(activeRun.id);
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<Bot class="h-6 w-6 text-teal-400" />
		Analysis
	</h1>
	<Button size="sm" onclick={() => (openStartDialog = true)} disabled={!appStore.activeProject}>
		<Play class="h-4 w-4" />
		New Analysis Run
	</Button>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<Dialog
	bind:open={openStartDialog}
	title="Start New Analysis Run"
	description="Queue the sequential Problem Analyst → Solution Architect → Implementation Planner pipeline."
>
	<form class="stack" onsubmit={startRun}>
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
			<Button variant="secondary" onclick={() => (openStartDialog = false)}>Cancel</Button>
			<button type="submit" disabled={busy || !appStore.activeProject}>Queue Analysis Run</button>
		</div>
	</form>
</Dialog>

{#if runs.length === 0}
	<div class="card row" style="justify-content: space-between;">
		<p class="muted" style="margin: 0;">No analysis runs yet for this project.</p>
		<Button size="sm" onclick={() => (openStartDialog = true)} disabled={!appStore.activeProject}>
			<Play class="h-4 w-4" />
			Start First Analysis
		</Button>
	</div>
{:else}
	<div class="card stack">
		<div class="row" style="justify-content: space-between;">
			<label style="min-width: 260px;">
				Selected Run
				<select bind:value={selectedRunId}>
					{#each runs as r (r.id)}
						<option value={r.id}>
							{r.id.slice(0, 8)} — {r.current_stage} ({r.status})
						</option>
					{/each}
				</select>
			</label>
			{#if activeRun}
				<div class="row">
					<span class="badge {statusBadgeClass(activeRun.status)}">{activeRun.status}</span>
					<button type="button" class="secondary" onclick={() => loadRunDetails(activeRun.id)}>
						Refresh Run
					</button>
					{#if activeRun.status !== 'completed' && activeRun.status !== 'cancelled' && activeRun.status !== 'failed'}
						<button type="button" class="danger" onclick={cancelRun}>Cancel</button>
					{/if}
					{#if activeRun.current_stage !== 'problem_analysis'}
						<button type="button" class="secondary" onclick={() => rollback('problem_analysis')}>
							Rollback to Problem Analysis
						</button>
					{/if}
				</div>
			{/if}
		</div>

		{#if activeRun?.error_message}
			<div class="error-banner">
				{formatRunErrorMessage(activeRun.error_message, activeRun.status)}
			</div>
		{/if}

		<h3>Execution History</h3>
		{#if executions.length === 0}
			<p class="muted">Waiting for sage-worker to claim this run...</p>
		{:else}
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
							<td><span class="badge {statusBadgeClass(ex.status)}">{ex.status}</span></td>
							<td class="muted">
								{ex.prompt_tokens ?? '—'} / {ex.completion_tokens ?? '—'}
							</td>
							<td class="muted">{ex.duration_ms ? `${ex.duration_ms} ms` : '—'}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		{/if}
	</div>

	<ArtifactPanel
		title="Problem Brief"
		artifacts={problemBriefs}
		{approvals}
		onRevise={handleRevise}
		onDecide={handleDecide}
	/>
{/if}
