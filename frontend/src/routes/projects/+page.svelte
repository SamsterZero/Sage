<script lang="ts">
	import { Folder, FolderKanban, GripVertical, Plus, Trash2, Users } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import { goto } from '$app/navigation';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { appStore } from '$lib/state.svelte';
	import type { Client, Project, ProjectStatus } from '$lib/types';

	let allProjects = $state<Project[]>([]);
	let allClients = $state<Client[]>([]);
	let showAllFolders = $state(true);
	let error = $state<string | null>(null);
	let busy = $state(false);
	let confirmDeleteProject = $state<Project | null>(null);
	let draggingProjectId = $state<string | null>(null);
	let dropTargetKey = $state<string | null>(null);

	const visibleProjects = $derived(showAllFolders ? allProjects : appStore.projects);

	$effect(() => {
		void appStore.projects;
		void loadAll();
	});

	async function loadAll() {
		try {
			const [projs, cls] = await Promise.all([
				appStore.client.listAllProjects(),
				appStore.client.listAllClients()
			]);
			allProjects = projs;
			allClients = cls;
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load projects');
		}
	}

	async function openProject(id: string) {
		appStore.selectProject(id);
		await goto(`/projects/${id}`);
	}

	async function setStatus(id: string, status: ProjectStatus) {
		try {
			await appStore.client.updateProject(id, { status });
			await Promise.all([loadAll(), appStore.refreshContext()]);
			toast.success(`Project marked ${status}`);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to update project');
			toast.error(error);
		}
	}

	async function moveProject(
		projectId: string,
		targetWorkspaceId: string | null,
		targetClientId: string | null
	) {
		try {
			await appStore.client.updateProject(projectId, {
				workspace_id: targetWorkspaceId,
				client_id: targetClientId
			});
			await Promise.all([loadAll(), appStore.refreshContext()]);
			toast.success('Project folder updated');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to move project');
			toast.error(error);
		}
	}

	function handleDrop(targetWorkspaceId: string | null, targetClientId: string | null) {
		dropTargetKey = null;
		if (!draggingProjectId) return;
		const pid = draggingProjectId;
		draggingProjectId = null;
		void moveProject(pid, targetWorkspaceId, targetClientId);
	}

	function availableClientsForProject(project: Project): Client[] {
		if (!project.workspace_id) {
			return allClients.filter((c) => c.workspace_id === null);
		}
		return allClients.filter((c) => c.workspace_id === project.workspace_id);
	}

	async function confirmDelete() {
		if (!confirmDeleteProject) return;
		const target = confirmDeleteProject;
		busy = true;
		error = null;
		try {
			await appStore.client.deleteProject(target.id);
			confirmDeleteProject = null;
			await Promise.all([loadAll(), appStore.refreshContext()]);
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
	<div class="row" style="gap: 0.5rem;">
		<Button
			variant="secondary"
			size="sm"
			onclick={() => {
				showAllFolders = !showAllFolders;
			}}
		>
			{showAllFolders ? 'Showing: All Folders' : 'Showing: Active Context'}
		</Button>
		<Button size="sm" onclick={() => (appStore.newProjectOpen = true)}>
			<Plus class="h-4 w-4" />
			New Project
		</Button>
	</div>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<div class="card">
	<h2>Organize Folders (Drag &amp; Drop)</h2>
	<p class="muted" style="margin-top: 0;">
		Drag any project row onto Standalone, a Workspace, or a Client folder below to reparent it.
	</p>
	<div class="row" style="flex-wrap: wrap; gap: 0.6rem;">
		<section
			aria-label="Drop project to make standalone"
			class="rounded-md border px-3 py-2 text-sm transition-colors {dropTargetKey === 'standalone'
				? 'border-teal-400 bg-teal-500/10'
				: 'border-[var(--border)] bg-[var(--bg)]'}"
			ondragover={(e) => {
				e.preventDefault();
				dropTargetKey = 'standalone';
			}}
			ondragleave={() => {
				if (dropTargetKey === 'standalone') dropTargetKey = null;
			}}
			ondrop={(e) => {
				e.preventDefault();
				handleDrop(null, null);
			}}
		>
			<Folder class="mr-1.5 inline h-4 w-4 text-slate-400" />
			Standalone (Unassigned)
		</section>
		{#each appStore.workspaces as ws (ws.id)}
			<section
				aria-label={`Drop project into workspace ${ws.name}`}
				class="rounded-md border px-3 py-2 text-sm transition-colors {dropTargetKey === `ws:${ws.id}`
					? 'border-teal-400 bg-teal-500/10'
					: 'border-[var(--border)] bg-[var(--bg)]'}"
				ondragover={(e) => {
					e.preventDefault();
					dropTargetKey = `ws:${ws.id}`;
				}}
				ondragleave={() => {
					if (dropTargetKey === `ws:${ws.id}`) dropTargetKey = null;
				}}
				ondrop={(e) => {
					e.preventDefault();
					handleDrop(ws.id, null);
				}}
			>
				<Folder class="mr-1.5 inline h-4 w-4 text-teal-400" />
				{ws.name}
			</section>
		{/each}
		{#each allClients as cl (cl.id)}
			<section
				aria-label={`Drop project into client ${cl.name}`}
				class="rounded-md border px-3 py-2 text-sm transition-colors {dropTargetKey === `cl:${cl.id}`
					? 'border-teal-400 bg-teal-500/10'
					: 'border-[var(--border)] bg-[var(--bg)]'}"
				ondragover={(e) => {
					e.preventDefault();
					dropTargetKey = `cl:${cl.id}`;
				}}
				ondragleave={() => {
					if (dropTargetKey === `cl:${cl.id}`) dropTargetKey = null;
				}}
				ondrop={(e) => {
					e.preventDefault();
					handleDrop(cl.workspace_id, cl.id);
				}}
			>
				<Users class="mr-1.5 inline h-4 w-4 text-sky-400" />
				{cl.name}
			</section>
		{/each}
	</div>
</div>

<section class="stack">
	<h2>{showAllFolders ? 'All Projects' : 'Workspace Projects'}</h2>
	{#if visibleProjects.length === 0}
		<div class="stack" style="align-items: flex-start;">
			<p class="muted" style="margin: 0;">No projects in this view yet.</p>
			<Button size="sm" onclick={() => (appStore.newProjectOpen = true)}>
				<Plus class="h-4 w-4" />
				Create First Project
			</Button>
		</div>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Workspace</th>
					<th>Client</th>
					<th>Status</th>
					<th>Actions</th>
				</tr>
			</thead>
			<tbody>
				{#each visibleProjects as p (p.id)}
					<tr
						draggable="true"
						class="cursor-pointer transition-colors hover:bg-[var(--surface-alt)]"
						ondragstart={() => {
							draggingProjectId = p.id;
						}}
						ondragend={() => {
							draggingProjectId = null;
							dropTargetKey = null;
						}}
						onclick={() => void openProject(p.id)}
					>
						<td>
							<div class="inline-flex items-center gap-1.5">
								<GripVertical class="h-4 w-4 shrink-0 cursor-grab text-slate-500" />
								<strong>{p.name}</strong>
							</div>
							{#if p.description}
								<div class="muted line-clamp-2">{p.description}</div>
							{/if}
						</td>
						<td>
							<select
								value={p.workspace_id ?? ''}
								onclick={(e) => e.stopPropagation()}
								onchange={(e) => {
									const wsVal = (e.currentTarget as HTMLSelectElement).value || null;
									void moveProject(p.id, wsVal, null);
								}}
							>
								<option value="">Standalone (none)</option>
								{#each appStore.workspaces as ws (ws.id)}
									<option value={ws.id}>{ws.name}</option>
								{/each}
							</select>
						</td>
						<td>
							<select
								value={p.client_id ?? ''}
								onclick={(e) => e.stopPropagation()}
								onchange={(e) => {
									const clVal = (e.currentTarget as HTMLSelectElement).value || null;
									void moveProject(p.id, p.workspace_id, clVal);
								}}
							>
								<option value="">No client</option>
								{#each availableClientsForProject(p) as cl (cl.id)}
									<option value={cl.id}>{cl.name}</option>
								{/each}
							</select>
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
</section>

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
