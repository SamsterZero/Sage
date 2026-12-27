<script lang="ts">
	import { FolderKanban, Plus, Trash2 } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import { goto } from '$app/navigation';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { appStore } from '$lib/state.svelte';
	import type { Project, ProjectStatus } from '$lib/types';

	let error = $state<string | null>(null);
	let busy = $state(false);
	let confirmDeleteProject = $state<Project | null>(null);

	async function openProject(id: string) {
		appStore.selectProject(id);
		await goto(`/projects/${id}`);
	}

	async function setStatus(id: string, status: ProjectStatus) {
		try {
			await appStore.client.updateProject(id, { status });
			await appStore.refreshContext();
			toast.success(`Project marked ${status}`);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to update project');
			toast.error(error);
		}
	}

	async function confirmDelete() {
		if (!confirmDeleteProject) return;
		const target = confirmDeleteProject;
		busy = true;
		error = null;
		try {
			await appStore.client.deleteProject(target.id);
			confirmDeleteProject = null;
			await appStore.refreshContext();
			toast.success(`Project "${target.name}" deleted`);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to delete project');
			toast.error(error);
		} finally {
			busy = false;
		}
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<FolderKanban class="h-6 w-6 text-teal-400" />
		Projects
	</h1>
	<Button
		size="sm"
		onclick={() => (appStore.newProjectOpen = true)}
		disabled={!appStore.activeWorkspace}
	>
		<Plus class="h-4 w-4" />
		New Project
	</Button>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<div class="card">
	<h2>Workspace Projects</h2>
	{#if appStore.projects.length === 0}
		<div class="stack" style="align-items: flex-start;">
			<p class="muted" style="margin: 0;">No projects in this workspace yet.</p>
			<Button
				size="sm"
				onclick={() => (appStore.newProjectOpen = true)}
				disabled={!appStore.activeWorkspace}
			>
				<Plus class="h-4 w-4" />
				Create First Project
			</Button>
		</div>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Status</th>
					<th>Actions</th>
				</tr>
			</thead>
			<tbody>
				{#each appStore.projects as p (p.id)}
					<tr
						class="cursor-pointer transition-colors hover:bg-[var(--surface-alt)]"
						onclick={() => void openProject(p.id)}
					>
						<td>
							<strong>{p.name}</strong>
							{#if p.description}
								<div class="muted line-clamp-2">{p.description}</div>
							{/if}
						</td>
						<td>
							<select
								value={p.status}
								onclick={(e) => e.stopPropagation()}
								onchange={(e) =>
									setStatus(p.id, (e.currentTarget as HTMLSelectElement).value as ProjectStatus)}
							>
								<option value="active">active</option>
								<option value="completed">completed</option>
								<option value="archived">archived</option>
							</select>
						</td>
						<td>
							<div class="row" style="flex-wrap: nowrap; gap: 0.4rem;">
								<Button
									variant="secondary"
									size="sm"
									onclick={(e) => {
										e.stopPropagation();
										void openProject(p.id);
									}}
								>
									Open
								</Button>
								<Button
									variant="ghost"
									size="sm"
									class="text-slate-400 hover:text-rose-400"
									onclick={(e) => {
										e.stopPropagation();
										confirmDeleteProject = p;
									}}
								>
									<Trash2 class="h-3.5 w-3.5" />
									Delete
								</Button>
							</div>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>

<Dialog
	open={confirmDeleteProject !== null}
	title="Delete Project"
	description="This will permanently delete the project, its ingested sources, and its analysis history."
>
	{#if confirmDeleteProject}
		<div class="stack">
			<p class="text-sm text-slate-300" style="margin: 0;">
				Are you sure you want to delete <strong>{confirmDeleteProject.name}</strong>?
			</p>
			<div class="row" style="justify-content: flex-end;">
				<Button
					variant="secondary"
					onclick={() => (confirmDeleteProject = null)}
					disabled={busy}
				>
					Cancel
				</Button>
				<Button variant="destructive" onclick={confirmDelete} disabled={busy}>
					{busy ? 'Deleting...' : 'Delete Project'}
				</Button>
			</div>
		</div>
	{/if}
</Dialog>
