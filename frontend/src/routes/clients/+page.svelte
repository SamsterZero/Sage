<script lang="ts">
	import { Plus, Users, X } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import { clientCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Client } from '$lib/types';

	let clients = $state<Client[]>([]);
	let name = $state('');
	let notes = $state('');
	let showCreate = $state(false);
	let error = $state<string | null>(null);
	let busy = $state(false);

	$effect(() => {
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId) {
			clients = [];
			return;
		}
		void load(wsId);
	});

	async function load(wsId: string) {
		error = null;
		try {
			clients = await appStore.client.listClients(wsId);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to load clients';
		}
	}

	async function create(e: SubmitEvent) {
		e.preventDefault();
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId) return;
		const parsed = clientCreateSchema.safeParse({ name, notes });
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid client input';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			await appStore.client.createClient(wsId, {
				name: parsed.data.name,
				notes: parsed.data.notes || undefined
			});
			name = '';
			notes = '';
			showCreate = false;
			await load(wsId);
			toast.success('Client created');
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create client';
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function remove(id: string) {
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId) return;
		try {
			await appStore.client.deleteClient(id);
			await load(wsId);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to delete client';
		}
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<Users class="h-6 w-6 text-teal-400" />
		Clients
	</h1>
	<Button
		variant={showCreate ? 'secondary' : 'default'}
		size="sm"
		onclick={() => (showCreate = !showCreate)}
	>
		{#if showCreate}
			<X class="h-4 w-4" />
			Close
		{:else}
			<Plus class="h-4 w-4" />
			Add Client
		{/if}
	</Button>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

{#if showCreate}
	<form class="card stack" onsubmit={create}>
		<h2>Add Client ({appStore.activeWorkspace?.name ?? 'No Workspace'})</h2>
		<div class="grid-2">
			<label>
				Client Name
				<input type="text" bind:value={name} required placeholder="Northstar Corp" />
			</label>
			<label>
				Notes
				<input type="text" bind:value={notes} placeholder="Retail operations engagement" />
			</label>
		</div>
		<div>
			<button type="submit" disabled={busy || !appStore.activeWorkspace}>Create Client</button>
		</div>
	</form>
{/if}

<div class="card">
	<h2>Workspace Clients</h2>
	{#if clients.length === 0}
		<p class="muted">No clients in this workspace yet.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Notes</th>
					<th></th>
				</tr>
			</thead>
			<tbody>
				{#each clients as c (c.id)}
					<tr>
						<td>{c.name}</td>
						<td class="muted">{c.notes ?? '—'}</td>
						<td><button type="button" class="danger" onclick={() => remove(c.id)}>Delete</button></td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>
