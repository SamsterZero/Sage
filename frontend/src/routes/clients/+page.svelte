<script lang="ts">
	import { Plus, Users } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { clientCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Client } from '$lib/types';

	let clients = $state<Client[]>([]);
	let name = $state('');
	let notes = $state('');
	let openCreate = $state(false);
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
			error = toUserErrorMessage(err, 'Failed to load clients');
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
			openCreate = false;
			await load(wsId);
			toast.success('Client created');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to create client');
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
			toast.success('Client deleted');
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to delete client');
			toast.error(error);
		}
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<Users class="h-6 w-6 text-teal-400" />
		Clients
	</h1>
	<Button size="sm" onclick={() => (openCreate = true)} disabled={!appStore.activeWorkspace}>
		<Plus class="h-4 w-4" />
		Add Client
	</Button>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<Dialog
	bind:open={openCreate}
	title="Add Client"
	description={`Add a client under workspace "${appStore.activeWorkspace?.name ?? ''}".`}
>
	<form class="stack" onsubmit={create}>
		<label>
			Client Name
			<input type="text" bind:value={name} required placeholder="Northstar Corp" />
		</label>
		<label>
			Notes
			<input type="text" bind:value={notes} placeholder="Retail operations engagement" />
		</label>
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" onclick={() => (openCreate = false)}>Cancel</Button>
			<button type="submit" disabled={busy || !appStore.activeWorkspace}>Create Client</button>
		</div>
	</form>
</Dialog>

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
