<script lang="ts">
	import { FolderPlus } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { projectCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Client } from '$lib/types';

	let { open = $bindable(false) }: { open: boolean } = $props();

	let allClients = $state<Client[]>([]);
	let name = $state('');
	let description = $state('');
	let workspaceId = $state('');
	let clientId = $state('');
	let error = $state<string | null>(null);
	let busy = $state(false);

	const filteredClients = $derived(
		workspaceId
			? allClients.filter((c) => c.workspace_id === workspaceId)
			: allClients.filter((c) => c.workspace_id === null)
	);

	$effect(() => {
		if (!open) return;
		workspaceId = appStore.activeWorkspace?.id ?? '';
		clientId = '';
		void appStore.client
			.listAllClients()
			.then((res) => (allClients = res))
			.catch((err) => (error = toUserErrorMessage(err, 'Failed to load clients')));
	});

	async function create(e: SubmitEvent) {
		e.preventDefault();
		const parsed = projectCreateSchema.safeParse({
			name,
			description,
			client_id: clientId || null
		});
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid project input';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			const proj = await appStore.client.createStandaloneProject({
				name: parsed.data.name,
				description: parsed.data.description || undefined,
				workspace_id: workspaceId || null,
				client_id: parsed.data.client_id ?? null
			});
			name = '';
			description = '';
			clientId = '';
			open = false;
			appStore.selectProject(proj.id);
			await appStore.refreshContext();
			toast.success(`Project "${proj.name}" created`);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to create project');
			toast.error(error);
		} finally {
			busy = false;
		}
	}
</script>

<Dialog
	bind:open
	title="New Project"
	description="Create a project inside a workspace/client folder or as a standalone project."
>
	{#if error}
		<div class="error-banner" style="margin-bottom: 0.75rem;">{error}</div>
	{/if}

	<form class="stack" onsubmit={create}>
		<label>
			Project Name
			<input type="text" bind:value={name} required placeholder="Invoice Reconciliation" />
		</label>
		<label>
			Workspace (optional)
			<select
				bind:value={workspaceId}
				onchange={() => {
					clientId = '';
				}}
			>
				<option value="">Standalone (no workspace)</option>
				{#each appStore.workspaces as ws (ws.id)}
					<option value={ws.id}>{ws.name}</option>
				{/each}
			</select>
		</label>
		<label>
			Client (optional)
			<select bind:value={clientId}>
				<option value="">No client folder</option>
				{#each filteredClients as c (c.id)}
					<option value={c.id}>{c.name}</option>
				{/each}
			</select>
		</label>
		<label>
			Description
			<textarea bind:value={description} placeholder="Scope and goals..."></textarea>
		</label>
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" onclick={() => (open = false)}>Cancel</Button>
			<Button type="submit" disabled={busy}>
				<FolderPlus class="h-4 w-4" />
				{busy ? 'Creating...' : 'Create Project'}
			</Button>
		</div>
	</form>
</Dialog>
