<script lang="ts">
	import {
		ArrowRight,
		Bot,
		FileText,
		FolderKanban,
		Layers,
		LayoutDashboard
	} from '@lucide/svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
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

	function badgeVariant(status: string): 'default' | 'ok' | 'warn' | 'danger' {
		const cls = statusBadgeClass(status);
		return cls === 'ok' || cls === 'warn' || cls === 'danger' ? cls : 'default';
	}
</script>

<h1>
	<LayoutDashboard class="h-6 w-6 text-sky-400" />
	Dashboard
</h1>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<div class="grid-3">
	<Card>
		<div class="row muted">
			<Layers class="h-4 w-4 text-sky-400" />
			<span>Active Workspace</span>
		</div>
		<h2 style="margin-top: 0.4rem;">{appStore.activeWorkspace?.name ?? 'None'}</h2>
		<a class="row muted" href="/workspaces">
			<span>Manage workspaces</span>
			<ArrowRight class="h-3.5 w-3.5" />
		</a>
	</Card>
	<Card>
		<div class="row muted">
			<FolderKanban class="h-4 w-4 text-sky-400" />
			<span>Active Project</span>
		</div>
		<h2 style="margin-top: 0.4rem;">{appStore.activeProject?.name ?? 'None'}</h2>
		<a class="row muted" href="/projects">
			<span>Manage projects</span>
			<ArrowRight class="h-3.5 w-3.5" />
		</a>
	</Card>
	<Card>
		<div class="row muted">
			<FileText class="h-4 w-4 text-sky-400" />
			<span>Ingested Sources</span>
		</div>
		<h2 style="margin-top: 0.4rem;">{sources.length}</h2>
		<a class="row muted" href="/sources">
			<span>Add or search sources</span>
			<ArrowRight class="h-3.5 w-3.5" />
		</a>
	</Card>
</div>

<Card class="stack">
	<div class="row" style="justify-content: space-between;">
		<h2 class="row">
			<Bot class="h-5 w-5 text-sky-400" />
			Recent Analysis Runs
		</h2>
		<a href="/analysis">
			<Button size="sm">
				Open Analysis
				<ArrowRight class="h-3.5 w-3.5" />
			</Button>
		</a>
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
						<td><Badge variant={badgeVariant(r.status)}>{r.status}</Badge></td>
						<td class="muted">{r.updated_at}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</Card>
