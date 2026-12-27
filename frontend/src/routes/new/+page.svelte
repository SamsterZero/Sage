<script lang="ts">
	import { FileText, Play, PlusCircle, Trash2, Upload } from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import { goto } from '$app/navigation';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Switch from '$lib/components/ui/Switch.svelte';
	import { toUserErrorMessage } from '$lib/errors';
	import { problemIntakeSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Client, ModelConfiguration } from '$lib/types';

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

	onMount(() => {
		void loadOptions();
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
					? `Problem "${res.project.name}" created and queued for analysis`
					: `Problem "${res.project.name}" saved`
			);
			await goto(`/projects/${res.project.id}`);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to create problem');
			toast.error(error);
		} finally {
			busy = false;
		}
	}
</script>

<div class="stack" style="max-width: 820px;">
	<div>
		<h1>
			<PlusCircle class="h-6 w-6 text-teal-400" />
			Start a New Problem
		</h1>
		<p class="muted">
			Describe your problem and/or drop supporting documents (PDF, DOCX, Markdown, JSON, TXT). SAGE
			will organize the project, index your evidence, and begin analysis automatically.
		</p>
	</div>

	{#if error}
		<div class="error-banner">{error}</div>
	{/if}

	<Card class="stack">
		<label>
			Problem Title (optional — derived automatically if omitted)
			<input
				type="text"
				bind:value={title}
				placeholder="e.g., Invoice reconciliation takes 12 hours per week"
			/>
		</label>

		<label>
			Problem Description (optional if documents are attached)
			<textarea
				bind:value={description}
				style="min-height: 150px;"
				placeholder="What is happening today, who is affected, and what constraints matter?"
			></textarea>
		</label>

		<div>
			<div class="muted" style="margin-bottom: 0.4rem;">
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
					'rounded-xl border-2 border-dashed p-6 text-center transition-colors',
					dragging
						? 'border-teal-400 bg-teal-500/10'
						: 'border-[var(--border)] bg-[var(--bg)] hover:border-[var(--muted)]'
				]}
			>
				<Upload class="mx-auto mb-2 h-7 w-7 text-teal-400" />
				<p class="text-sm text-[var(--text)]" style="margin: 0 0 0.5rem;">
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
				<div class="stack" style="margin-top: 0.75rem;">
					{#each files as f, i (f.name + f.size)}
						<div class="row" style="justify-content: space-between; padding: 0.45rem 0.65rem; background: var(--bg); border: 1px solid var(--border); border-radius: 8px;">
							<div class="row">
								<FileText class="h-4 w-4 text-teal-400" />
								<span class="text-sm">{f.name}</span>
								<Badge>{Math.max(1, Math.round(f.size / 1024))} KB</Badge>
							</div>
							<button
								type="button"
								class="secondary"
								style="padding: 0.25rem 0.5rem;"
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
				class="secondary"
				onclick={() => (showOptions = !showOptions)}
			>
				{showOptions ? 'Hide' : 'Show'} Optional Client & Model Settings
			</button>

			{#if showOptions}
				<div class="grid-2" style="margin-top: 0.75rem;">
					<label>
						Client (optional)
						<select bind:value={clientId}>
							<option value="">Personal / Unassigned</option>
							{#each clients as c (c.id)}
								<option value={c.id}>{c.name}</option>
							{/each}
						</select>
					</label>
					<label>
						Model Configuration
						<select bind:value={modelConfigId}>
							<option value="">Default Model</option>
							{#each models as m (m.id)}
								<option value={m.id}>{m.name} ({m.model_identifier})</option>
							{/each}
						</select>
					</label>
					<div class="row" style="align-items: flex-end; padding-bottom: 0.45rem;">
						<Switch bind:checked={autoAdvance} label="Auto-advance past approval gates" />
					</div>
				</div>
			{/if}
		</div>

		<div class="row" style="justify-content: flex-end; padding-top: 0.5rem;">
			<Button variant="secondary" onclick={() => submitProblem(false)} disabled={busy}>
				Save Without Starting
			</Button>
			<Button onclick={() => submitProblem(true)} disabled={busy}>
				<Play class="h-4 w-4" />
				{busy ? 'Creating & Ingesting...' : 'Start Analysis'}
			</Button>
		</div>
	</Card>
</div>
