<script lang="ts">
	import { Folder, GripVertical, Layers, Plus, Users } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { clientCreateSchema, workspaceCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Client } from '$lib/types';

	let clients = $state<Client[]>([]);
	let wsName = $state('');
	let wsSlug = $state('');
	let openCreateWorkspace = $state(false);

	let clientName = $state('');
	let clientNotes = $state('');
	let clientWorkspaceId = $state('');
	let openCreateClient = $state(false);

	let error = $state<string | null>(null);
	let busy = $state(false);
	let draggingClientId = $state<string | null>(null);
	let dropTargetKey = $state<string | null>(null);

	$effect(() => {
		void appStore.workspaces;
		void loadClients();
	});

	function openAddClient() {
		clientWorkspaceId = appStore.activeWorkspace?.id ?? '';
		openCreateClient = true;
	}

	async function loadClients() {
		try {
			clients = await appStore.client.listAllClients();
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load clients');
		}
	}

	async function createWorkspace(e: SubmitEvent) {
		e.preventDefault();
		const parsed = workspaceCreateSchema.safeParse({ name: wsName, slug: wsSlug });
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid workspace input';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			const ws = await appStore.client.createWorkspace({
				name: parsed.data.name,
				slug: parsed.data.slug || undefined
			});
			wsName = '';
			wsSlug = '';
			openCreateWorkspace = false;
			appStore.selectWorkspace(ws.id);
			await appStore.refreshContext();
			toast.success(`Workspace "${ws.name}" created`);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to create workspace');
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function removeWorkspace(id: string) {
		error = null;
		try {
			await appStore.client.deleteWorkspace(id);
			await Promise.all([loadClients(), appStore.refreshContext()]);
			toast.success('Workspace deleted');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to delete workspace');
			toast.error(error);
		}
	}

	async function createClient(e: SubmitEvent) {
		e.preventDefault();
		const parsed = clientCreateSchema.safeParse({ name: clientName, notes: clientNotes });
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid client input';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			await appStore.client.createStandaloneClient({
				name: parsed.data.name,
				notes: parsed.data.notes || undefined,
				workspace_id: clientWorkspaceId || null
			});
			clientName = '';
			clientNotes = '';
			openCreateClient = false;
			await Promise.all([loadClients(), appStore.refreshContext()]);
			toast.success('Client created');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to create client');
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function moveClient(clientId: string, targetWorkspaceId: string | null) {
		try {
			await appStore.client.updateClient(clientId, { workspace_id: targetWorkspaceId });
			await Promise.all([loadClients(), appStore.refreshContext()]);
			toast.success(targetWorkspaceId ? 'Client moved to workspace' : 'Client marked standalone');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to move client');
			toast.error(error);
		}
	}

	async function removeClient(id: string) {
		try {
			await appStore.client.deleteClient(id);
			await Promise.all([loadClients(), appStore.refreshContext()]);
			toast.success('Client deleted');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to delete client');
			toast.error(error);
		}
	}

	function handleDrop(targetWorkspaceId: string | null) {
		dropTargetKey = null;
		if (!draggingClientId) return;
		const id = draggingClientId;
		draggingClientId = null;
		void moveClient(id, targetWorkspaceId);
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<Layers class="h-6 w-6 text-teal-400" />
		Workspaces &amp; Clients
	</h1>
	<div class="row" style="gap: 0.5rem;">
		<Button variant="secondary" size="sm" onclick={openAddClient}>
			<Users class="h-4 w-4" />
			Add Client
		</Button>
		<Button size="sm" onclick={() => (openCreateWorkspace = true)}>
			<Plus class="h-4 w-4" />
			New Workspace
		</Button>
	</div>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<Dialog
	bind:open={openCreateWorkspace}
	title="New Workspace"
	description="Isolate personal problem-solving from freelance client engagements."
>
	<form class="stack" onsubmit={createWorkspace}>
		<label>
			Name
			<input type="text" bind:value={wsName} required placeholder="Freelance Clients" />
		</label>
		<label>
			Slug (optional)
			<input type="text" bind:value={wsSlug} placeholder="freelance-clients" />
		</label>
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" onclick={() => (openCreateWorkspace = false)}>Cancel</Button>
			<button type="submit" disabled={busy}>Create Workspace</button>
		</div>
	</form>
</Dialog>

<Dialog
	bind:open={openCreateClient}
	title="Add Client"
	description="Create a client folder inside a workspace or as a standalone client."
>
	<form class="stack" onsubmit={createClient}>
		<label>
			Client Name
			<input type="text" bind:value={clientName} required placeholder="Northstar Corp" />
		</label>
		<label>
			Workspace (optional)
			<select bind:value={clientWorkspaceId}>
				<option value="">Standalone (no workspace)</option>
				{#each appStore.workspaces as ws (ws.id)}
					<option value={ws.id}>{ws.name}</option>
				{/each}
			</select>
		</label>
		<label>
			Notes
			<input type="text" bind:value={clientNotes} placeholder="Retail operations engagement" />
		</label>
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" onclick={() => (openCreateClient = false)}>Cancel</Button>
			<button type="submit" disabled={busy}>Create Client</button>
		</div>
	</form>
</Dialog>

<div class="card">
	<h2>Organize Client Folders (Drag &amp; Drop)</h2>
	<p class="muted" style="margin-top: 0;">
		Drag any client row onto a workspace folder (or use the Workspace selector) to move it.
	</p>
	<div class="row" style="flex-wrap: wrap; gap: 0.6rem;">
		<section
			aria-label="Drop client to make standalone"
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
				handleDrop(null);
			}}
		>
			<Folder class="mr-1.5 inline h-4 w-4 text-slate-400" />
			Standalone (No Workspace)
		</section>
		{#each appStore.workspaces as ws (ws.id)}
			<section
				aria-label={`Drop client into workspace ${ws.name}`}
				class="rounded-md border px-3 py-2 text-sm transition-colors {dropTargetKey === ws.id
					? 'border-teal-400 bg-teal-500/10'
					: 'border-[var(--border)] bg-[var(--bg)]'}"
				ondragover={(e) => {
					e.preventDefault();
					dropTargetKey = ws.id;
				}}
				ondragleave={() => {
					if (dropTargetKey === ws.id) dropTargetKey = null;
				}}
				ondrop={(e) => {
					e.preventDefault();
					handleDrop(ws.id);
				}}
			>
				<Folder class="mr-1.5 inline h-4 w-4 text-teal-400" />
				{ws.name}
			</section>
		{/each}
	</div>
</div>

<div class="grid-2" style="align-items: start; gap: 1.5rem;">
	<section class="stack">
		<h2>Workspaces ({appStore.workspaces.length})</h2>
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Slug</th>
					<th>Type</th>
					<th>Clients</th>
					<th></th>
				</tr>
			</thead>
			<tbody>
				{#each appStore.workspaces as ws (ws.id)}
					<tr>
						<td>{ws.name}</td>
						<td><code>{ws.slug}</code></td>
						<td>{ws.is_personal ? 'Personal' : 'Standard'}</td>
						<td class="muted">{clients.filter((c) => c.workspace_id === ws.id).length}</td>
						<td class="row">
							<button type="button" class="secondary" onclick={() => appStore.selectWorkspace(ws.id)}>
								Select
							</button>
							{#if !ws.is_personal}
								<button type="button" class="danger" onclick={() => removeWorkspace(ws.id)}>
									Delete
								</button>
							{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</section>

	<section class="stack">
		<h2>Clients ({clients.length})</h2>
	{#if clients.length === 0}
		<p class="muted">No clients yet.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Workspace</th>
					<th>Notes</th>
					<th></th>
				</tr>
			</thead>
			<tbody>
				{#each clients as c (c.id)}
					<tr
						draggable="true"
						ondragstart={() => {
							draggingClientId = c.id;
						}}
						ondragend={() => {
							draggingClientId = null;
							dropTargetKey = null;
						}}
					>
						<td>
							<span class="inline-flex items-center gap-1.5">
								<GripVertical class="h-4 w-4 cursor-grab text-slate-500" />
								{c.name}
							</span>
						</td>
						<td>
							<select
								value={c.workspace_id ?? ''}
								onchange={(e) => {
									const val = (e.currentTarget as HTMLSelectElement).value;
									void moveClient(c.id, val || null);
								}}
							>
								<option value="">Standalone (none)</option>
								{#each appStore.workspaces as ws (ws.id)}
									<option value={ws.id}>{ws.name}</option>
								{/each}
							</select>
						</td>
						<td class="muted">{c.notes ?? '—'}</td>
						<td>
							<button type="button" class="danger" onclick={() => removeClient(c.id)}>
								Delete
							</button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
	</section>
</div>
