<script lang="ts">
	import { ArrowRight, Bot, FileText } from '@lucide/svelte';
	import { goto } from '$app/navigation';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import { statusBadgeClass } from '$lib/diff';
	import { toUserErrorMessage } from '$lib/errors';
	import { appStore } from '$lib/state.svelte';
	import type { AnalysisRun, Source } from '$lib/types';

	let runs = $state<AnalysisRun[]>([]);
	let sources = $state<Source[]>([]);
	let loadingSummary = $state(false);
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
		loadingSummary = true;
		error = null;
		try {
			[runs, sources] = await Promise.all([
				appStore.client.listAnalyses(projectId),
				appStore.client.listSources(projectId)
			]);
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
			<a
				class="row muted"
				href={appStore.activeProject ? `/projects/${appStore.activeProject.id}` : '/projects'}
			>
				<span>Review stages & approvals</span>
				<ArrowRight class="h-3.5 w-3.5" />
			</a>
		</Card>
	</div>

	<Card class="stack">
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
	</Card>
{/if}
