<script lang="ts">
	import ArtifactPanel from '$lib/components/ArtifactPanel.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { appStore } from '$lib/state.svelte';
	import type { AgentArtifact, AnalysisRun, Approval, ApprovalStatus } from '$lib/types';

	let runs = $state<AnalysisRun[]>([]);
	let selectedRunId = $state('');
	let artifacts = $state<AgentArtifact[]>([]);
	let approvals = $state<Approval[]>([]);
	let error = $state<string | null>(null);

	const plans = $derived(artifacts.filter((a) => a.artifact_type === 'implementation_plan'));
	const latestPlan = $derived(plans[plans.length - 1]);

	$effect(() => {
		const pid = appStore.activeProject?.id;
		if (!pid) {
			runs = [];
			artifacts = [];
			approvals = [];
			return;
		}
		void loadRuns(pid);
	});

	$effect(() => {
		if (!selectedRunId) return;
		void loadDetails(selectedRunId);
	});

	async function loadRuns(projectId: string) {
		error = null;
		try {
			runs = await appStore.client.listAnalyses(projectId);
			if (runs.length > 0 && !runs.some((r) => r.id === selectedRunId)) {
				selectedRunId = runs[0].id;
			}
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load runs');
		}
	}

	async function loadDetails(runId: string) {
		try {
			[artifacts, approvals] = await Promise.all([
				appStore.client.listRunArtifacts(runId),
				appStore.client.listRunApprovals(runId)
			]);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load implementation plan');
		}
	}

	async function handleRevise(artifactId: string, content: Record<string, unknown>) {
		await appStore.client.reviseArtifact(artifactId, content);
		await loadDetails(selectedRunId);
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
		await loadDetails(selectedRunId);
	}

	function exportJson() {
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
</script>

<h1>Implementation Plan</h1>
{#if error}
	<div class="error-banner">{error}</div>
{/if}

<div class="card row" style="justify-content: space-between;">
	{#if runs.length > 0}
		<label style="min-width: 260px;">
			Analysis Run
			<select bind:value={selectedRunId}>
				{#each runs as r (r.id)}
					<option value={r.id}>{r.id.slice(0, 8)} — {r.current_stage} ({r.status})</option>
				{/each}
			</select>
		</label>
	{/if}
	<button type="button" class="secondary" onclick={exportJson} disabled={!latestPlan}>Export JSON</button>
</div>

<ArtifactPanel
	title="Implementation Plan Artifact"
	artifacts={plans}
	{approvals}
	onRevise={handleRevise}
	onDecide={handleDecide}
/>
