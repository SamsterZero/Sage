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

	const designs = $derived(artifacts.filter((a) => a.artifact_type === 'solution_design'));
	const latestDesign = $derived(designs[designs.length - 1]);
	const recommended = $derived(
		latestDesign?.content?.recommended_approach as Record<string, unknown> | undefined
	);
	const alternatives = $derived(
		(latestDesign?.content?.alternative_approaches as Record<string, unknown>[] | undefined) ?? []
	);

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
			error = toUserErrorMessage(err, 'Failed to load solution design');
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
</script>

<h1>Solution Design</h1>
{#if error}
	<div class="error-banner">{error}</div>
{/if}

{#if runs.length > 0}
	<div class="card row">
		<label style="min-width: 260px;">
			Analysis Run
			<select bind:value={selectedRunId}>
				{#each runs as r (r.id)}
					<option value={r.id}>{r.id.slice(0, 8)} — {r.current_stage} ({r.status})</option>
				{/each}
			</select>
		</label>
	</div>
{/if}

{#if recommended}
	<div class="card stack">
		<h2>Solution Comparison</h2>
		<div class="grid-2">
			<div class="card" style="background: var(--bg); border-color: var(--ok);">
				<span class="badge ok">Recommended</span>
				<h3 style="margin-top: 0.4rem;">{recommended.name}</h3>
				<div class="muted">Category: {recommended.category} · Cost: {recommended.estimated_cost_tier}</div>
				<p>{recommended.summary}</p>
			</div>
			{#each alternatives as alt (String(alt.id ?? alt.name))}
				<div class="card" style="background: var(--bg);">
					<span class="badge">Alternative</span>
					<h3 style="margin-top: 0.4rem;">{alt.name}</h3>
					<div class="muted">Category: {alt.category} · Cost: {alt.estimated_cost_tier}</div>
					<p>{alt.summary}</p>
				</div>
			{/each}
		</div>
	</div>
{/if}

<ArtifactPanel
	title="Solution Design Artifact"
	artifacts={designs}
	{approvals}
	onRevise={handleRevise}
	onDecide={handleDecide}
/>
