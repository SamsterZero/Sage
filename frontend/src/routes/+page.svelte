<script lang="ts">
	import { statusBadgeClass } from '$lib/diff';
	import { appStore } from '$lib/state.svelte';
	import type { AnalysisRun, Source } from '$lib/types';

	let runs = $state<AnalysisRun[]>([]);
	let sources = $state<Source[]>([]);
	let error = $state<string | null>(null);

	$effect(() => {
		const pid = appStore.activeProject?.id;
		if (!pid) {
			runs = [];
			sources = [];
			return;
		}
		void loadSummary(pid);
	});

	async function loadSummary(projectId: string) {
		error = null;
		try {
			[runs, sources] = await Promise.all([
				appStore.client.listAnalyses(projectId),
				appStore.client.listSources(projectId)
			]);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to load dashboard';
		}
	}
</script>

<h1>Dashboard</h1>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<div class="grid-3">
	<div class="card">
		<div class="muted">Active Workspace</div>
		<h2>{appStore.activeWorkspace?.name ?? 'None'}</h2>
		<a class="muted" href="/workspaces">Manage workspaces →</a>
	</div>
	<div class="card">
		<div class="muted">Active Project</div>
		<h2>{appStore.activeProject?.name ?? 'None'}</h2>
		<a class="muted" href="/projects">Manage projects →</a>
	</div>
	<div class="card">
		<div class="muted">Ingested Sources</div>
		<h2>{sources.length}</h2>
		<a class="muted" href="/sources">Add or search sources →</a>
	</div>
</div>

<div class="card stack">
	<div class="row" style="justify-content: space-between;">
		<h2>Recent Analysis Runs</h2>
		<a href="/analysis"><button>Open Analysis</button></a>
	</div>
	{#if runs.length === 0}
		<p class="muted">No analysis runs yet for this project.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Run ID</th>
					<th>Stage</th>
					<th>Status</th>
					<th>Updated</th>
				</tr>
			</thead>
			<tbody>
				{#each runs as r (r.id)}
					<tr>
						<td><code>{r.id.slice(0, 8)}</code></td>
						<td>{r.current_stage}</td>
						<td><span class="badge {statusBadgeClass(r.status)}">{r.status}</span></td>
						<td class="muted">{r.updated_at}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>
