<script lang="ts">
	import { FileText, Play, Trash2, Upload } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import { goto } from '$app/navigation';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import Switch from '$lib/components/ui/Switch.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { problemIntakeSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Client, ModelConfiguration } from '$lib/types';

	let { open = $bindable(false) }: { open: boolean } = $props();

	let title = $state('');
	let description = $state('');
	let files = $state<File[]>([]);
	let dragging = $state(false);
	let showOptions = $state(false);
	let clientId = $state('');
	let modelConfigId = $state('');
	let autoAdvance = $state(false);
	let clients = $state<Client[]>([]);
	let models = $state<ModelConfiguration[]>([]);
	let busy = $state(false);
	let error = $state<string | null>(null);

	$effect(() => {
		if (open) {
			void loadOptions();
		}
	});

	async function loadOptions() {
		try {
			models = await appStore.client.listModels();
			if (appStore.activeWorkspace) {
				clients = await appStore.client.listClients(appStore.activeWorkspace.id);
			}
		} catch {
			// non-blocking; defaults work without preloading
		}
	}

	function addFiles(incoming: FileList | null) {
		if (!incoming) return;
		const next = [...files];
		for (const f of Array.from(incoming)) {
			if (!next.some((existing) => existing.name === f.name && existing.size === f.size)) {
				next.push(f);
			}
		}
		files = next;
	}

	function removeFile(index: number) {
		files = files.filter((_, i) => i !== index);
	}

	function onDrop(e: DragEvent) {
		e.preventDefault();
		dragging = false;
		addFiles(e.dataTransfer?.files ?? null);
	}

	function resetForm() {
		title = '';
		description = '';
		files = [];
		clientId = '';
		modelConfigId = '';
		autoAdvance = false;
		showOptions = false;
		error = null;
	}

	async function submitProblem(startAnalysis: boolean) {
		error = null;
		const parsed = problemIntakeSchema.safeParse({
			title,
			description,
			fileCount: files.length
		});
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid problem input';
			toast.error(error);
			return;
		}

		busy = true;
		try {
			const res = await appStore.client.createProblem({
				title: title.trim() || undefined,
				description: description.trim() || undefined,
				files,
				workspace_id: appStore.activeWorkspace?.id,
				client_id: clientId || undefined,
				model_config_id: modelConfigId || undefined,
				auto_advance: autoAdvance,
				start_analysis: startAnalysis
			});

			for (const outcome of res.file_outcomes) {
				if (outcome.status === 'duplicate') {
					toast.warning(`Skipped duplicate: ${outcome.filename}`);
				} else if (outcome.status === 'error') {
					toast.error(`${outcome.filename}: ${outcome.detail ?? 'Unsupported file'}`);
				}
			}

			appStore.selectWorkspace(res.workspace.id);
			appStore.selectProject(res.project.id);
			await appStore.refreshContext();

			toast.success(
				startAnalysis
					? `Problem "${res.project.name}" created and analysis queued`
					: `Problem "${res.project.name}" created`
			);
			resetForm();
			open = false;
			await goto(`/projects/${res.project.id}`);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to create problem');
			toast.error(error);
		} finally {
			busy = false;
		}
	}
</script>

<Dialog
	bind:open
	title="New Problem"
	description="Describe the problem and/or upload supporting documents to start solving."
>
	{#if error}
		<div class="error-banner" style="margin-bottom: 0.75rem;">{error}</div>
	{/if}

	<form
		class="stack"
		onsubmit={(e) => {
			e.preventDefault();
			void submitProblem(true);
		}}
	>
		<label>
			Problem Title (optional — auto-derived if left blank)
			<input bind:value={title} placeholder="e.g. Support ticket triage bottleneck" />
		</label>

		<label>
			Problem Description (optional if uploading documents)
			<textarea
				bind:value={description}
				placeholder="What is the business problem, who is affected, and what constraints or goals matter?"
			></textarea>
		</label>

		<div>
			<div class="muted text-xs" style="margin-bottom: 0.35rem;">
				Supporting Documents (PDF, DOCX, Markdown, JSON, Plain Text)
			</div>
			<section
				aria-label="Document drop zone"
				ondragover={(e) => {
					e.preventDefault();
					dragging = true;
				}}
				ondragleave={() => (dragging = false)}
				ondrop={onDrop}
				class={[
					'rounded-xl border-2 border-dashed p-5 text-center transition-colors',
					dragging
						? 'border-teal-400 bg-teal-500/10'
						: 'border-[var(--border)] bg-[var(--bg)] hover:border-[var(--muted)]'
				]}
			>
				<Upload class="mx-auto mb-2 h-6 w-6 text-teal-400" />
				<p class="text-xs text-[var(--text)]" style="margin: 0 0 0.5rem;">
					Drag and drop files here, or browse from your computer
				</p>
				<label class="inline-flex cursor-pointer items-center gap-2 rounded-md border border-[var(--border)] bg-[var(--surface-alt)] px-3 py-1.5 text-xs font-medium text-[var(--text)] hover:bg-[var(--border)]">
					<span>Select Files</span>
					<input
						type="file"
						multiple
						accept=".pdf,.docx,.md,.markdown,.json,.txt"
						class="hidden"
						onchange={(e) => addFiles((e.currentTarget as HTMLInputElement).files)}
					/>
				</label>
			</section>

			{#if files.length > 0}
				<div class="stack" style="margin-top: 0.6rem;">
					{#each files as f, i (f.name + f.size)}
						<div class="row" style="justify-content: space-between; padding: 0.4rem 0.6rem; background: var(--bg); border: 1px solid var(--border); border-radius: 8px;">
							<div class="row">
								<FileText class="h-4 w-4 text-teal-400" />
								<span class="text-xs">{f.name}</span>
								<Badge>{Math.max(1, Math.round(f.size / 1024))} KB</Badge>
							</div>
							<button
								type="button"
								class="secondary"
								style="padding: 0.2rem 0.45rem;"
								onclick={() => removeFile(i)}
								aria-label={`Remove ${f.name}`}
							>
								<Trash2 class="h-3.5 w-3.5" />
							</button>
						</div>
					{/each}
				</div>
			{/if}
		</div>

		<div>
			<button
				type="button"
				class="secondary text-xs"
				onclick={() => (showOptions = !showOptions)}
			>
				{showOptions ? 'Hide optional settings' : 'Optional: Client & AI provider settings'}
			</button>

			{#if showOptions}
				<div class="grid-2" style="margin-top: 0.65rem;">
					<label>
						Client (optional)
						<select bind:value={clientId}>
							<option value="">No client</option>
							{#each clients as c (c.id)}
								<option value={c.id}>{c.name}</option>
							{/each}
						</select>
					</label>
					<label>
						AI Provider Override (optional)
						<select bind:value={modelConfigId}>
							<option value="">Use agent / global default</option>
							{#each models as m (m.id)}
								<option value={m.id}>{m.name} ({m.model_identifier})</option>
							{/each}
						</select>
					</label>
				</div>
				<div style="margin-top: 0.65rem;">
					<Switch bind:checked={autoAdvance} label="Auto-advance past approval gates" />
				</div>
			{/if}
		</div>

		<div class="row" style="justify-content: flex-end; gap: 0.65rem;">
			<Button type="button" variant="secondary" onclick={() => (open = false)} disabled={busy}>
				Cancel
			</Button>
			<Button
				type="button"
				variant="secondary"
				onclick={() => submitProblem(false)}
				disabled={busy}
			>
				Save Evidence Only
			</Button>
			<Button type="submit" disabled={busy}>
				<Play class="h-4 w-4" />
				{busy ? 'Creating...' : 'Start Analysis'}
			</Button>
		</div>
	</form>
</Dialog>
