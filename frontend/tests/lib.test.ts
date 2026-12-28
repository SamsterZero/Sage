import { describe, expect, test } from 'bun:test';
import { ApiError, createSageClient } from '../src/lib/api';
import { computeJsonDiff, statusBadgeClass } from '../src/lib/diff';
import {
	manualSourceSchema,
	modelCreateSchema,
	problemIntakeSchema,
	workspaceCreateSchema
} from '../src/lib/schemas';

describe('diff helpers', () => {
	test('computeJsonDiff detects added, removed, and changed fields', () => {
		const diffs = computeJsonDiff(
			{ executive_summary: 'old', removed_field: 1, unchanged: true },
			{ executive_summary: 'new', added_field: ['a'], unchanged: true }
		);
		expect(diffs.map((d) => `${d.key}:${d.kind}`)).toEqual([
			'added_field:added',
			'executive_summary:changed',
			'removed_field:removed'
		]);
	});

	test('statusBadgeClass maps statuses', () => {
		expect(statusBadgeClass('approved')).toBe('ok');
		expect(statusBadgeClass('awaiting_approval')).toBe('warn');
		expect(statusBadgeClass('failed')).toBe('danger');
		expect(statusBadgeClass('draft')).toBe('');
	});
});

describe('createSageClient', () => {
	test('attaches Bearer token and parses error detail', async () => {
		const originalFetch = globalThis.fetch;
		try {
			globalThis.fetch = (async (_url: string | URL | Request, init?: RequestInit) => {
				const headers = new Headers(init?.headers);
				expect(headers.get('Authorization')).toBe('Bearer secret-xyz');
				return new Response(JSON.stringify({ detail: 'Invalid request' }), {
					status: 422,
					headers: { 'Content-Type': 'application/json' }
				});
			}) as typeof fetch;

			const client = createSageClient({ baseUrl: 'http://127.0.0.1:8000', apiKey: 'secret-xyz' });
			await expect(client.health()).rejects.toThrow(ApiError);
		} finally {
			globalThis.fetch = originalFetch;
		}
	});

	test('createProblem submits multipart FormData to /api/v1/problems', async () => {
		const originalFetch = globalThis.fetch;
		try {
			globalThis.fetch = (async (url: string | URL | Request, init?: RequestInit) => {
				expect(String(url)).toBe('http://127.0.0.1:8000/api/v1/problems');
				expect(init?.method).toBe('POST');
				expect(init?.body).toBeInstanceOf(FormData);
				const form = init?.body as FormData;
				expect(form.get('title')).toBe('Billing Bottleneck');
				expect(form.get('description')).toBe('Manual invoice entry takes 6h/week');
				expect(form.get('start_analysis')).toBe('true');
				expect(form.get('auto_advance')).toBe('false');
				expect(form.getAll('files').length).toBe(1);

				return new Response(
					JSON.stringify({
						workspace: { id: 'ws-1', name: 'Personal', slug: 'personal', is_personal: true },
						project: {
							id: 'proj-1',
							workspace_id: 'ws-1',
							client_id: null,
							name: 'Billing Bottleneck',
							description: null,
							status: 'active'
						},
						sources: [],
						file_outcomes: [{ filename: 'notes.md', status: 'ingested', source_id: 'src-1' }],
						run: {
							id: 'run-1',
							project_id: 'proj-1',
							status: 'queued',
							current_stage: 'problem_analyst',
							auto_advance: false,
							error_message: null,
							started_at: null,
							completed_at: null,
							created_at: '2026-01-01T00:00:00Z'
						}
					}),
					{
						status: 201,
						headers: { 'Content-Type': 'application/json' }
					}
				);
			}) as typeof fetch;

			const client = createSageClient({ baseUrl: 'http://127.0.0.1:8000' });
			const file = new File(['# Notes'], 'notes.md', { type: 'text/markdown' });
			const res = await client.createProblem({
				title: ' Billing Bottleneck ',
				description: ' Manual invoice entry takes 6h/week ',
				files: [file]
			});
			expect(res.project.id).toBe('proj-1');
			expect(res.run?.id).toBe('run-1');
		} finally {
			globalThis.fetch = originalFetch;
		}
	});

	test('listProviders and setAgentAssignment call multi-provider endpoints', async () => {
		const originalFetch = globalThis.fetch;
		try {
			globalThis.fetch = (async (url: string | URL | Request, init?: RequestInit) => {
				if (String(url).endsWith('/api/v1/models/providers')) {
					return new Response(
						JSON.stringify([
							{
								provider_type: 'openai',
								display_name: 'OpenAI',
								category: 'cloud',
								default_endpoint: 'https://api.openai.com',
								requires_api_key: true,
								supports_discovery: true,
								supports_pull: false
							}
						]),
						{ status: 200, headers: { 'Content-Type': 'application/json' } }
					);
				}
				expect(init?.method).toBe('PUT');
				return new Response(
					JSON.stringify({
						agent_name: 'solution_architect',
						model_config_id: 'm-1',
						updated_at: '2026-01-01T00:00:00Z'
					}),
					{ status: 200, headers: { 'Content-Type': 'application/json' } }
				);
			}) as typeof fetch;

			const client = createSageClient({ baseUrl: 'http://127.0.0.1:8000' });
			const providers = await client.listProviders();
			expect(providers[0]?.provider_type).toBe('openai');
			const assigned = await client.setAgentAssignment('solution_architect', 'm-1');
			expect(assigned.model_config_id).toBe('m-1');
		} finally {
			globalThis.fetch = originalFetch;
		}
	});
});

describe('zod schemas', () => {
	test('validates workspace, manual source, and model configs', () => {
		expect(workspaceCreateSchema.safeParse({ name: '  ', slug: '' }).success).toBe(false);
		expect(workspaceCreateSchema.safeParse({ name: 'Ops', slug: 'ops-team' }).success).toBe(true);
		expect(manualSourceSchema.safeParse({ name: 'Intake', content: 'Slow billing' }).success).toBe(
			true
		);
		expect(
			modelCreateSchema.safeParse({
				name: 'Local',
				runtime_mode: 'external',
				endpoint: 'ftp://localhost:11434',
				model_identifier: 'qwen3:4b',
				context_window: 8192,
				is_default: true
			}).success
		).toBe(false);
	});

	test('validates problemIntakeSchema', () => {
		expect(
			problemIntakeSchema.safeParse({ title: 'Empty', description: '   ', fileCount: 0 }).success
		).toBe(false);
		expect(
			problemIntakeSchema.safeParse({ title: '', description: 'Manual triage', fileCount: 0 })
				.success
		).toBe(true);
		expect(
			problemIntakeSchema.safeParse({ title: '', description: '', fileCount: 2 }).success
		).toBe(true);
		expect(
			modelCreateSchema.safeParse({
				name: 'OpenAI Cloud',
				provider_type: 'openai',
				runtime_mode: 'external',
				endpoint: 'https://api.openai.com',
				model_identifier: 'gpt-4o-mini',
				context_window: 16384,
				is_default: false,
				api_key: 'sk-test'
			}).success
		).toBe(true);
	});

	test('optional hierarchy client and project endpoints support standalone and reparenting', async () => {
		const calls: Array<{ url: string; method: string; body: string | null }> = [];
		const originalFetch = globalThis.fetch;
		try {
			globalThis.fetch = (async (url: string | URL | Request, init?: RequestInit) => {
				calls.push({
					url: String(url),
					method: init?.method ?? 'GET',
					body: typeof init?.body === 'string' ? init.body : null
				});
				return new Response(JSON.stringify([]), {
					status: 200,
					headers: { 'Content-Type': 'application/json' }
				});
			}) as typeof fetch;

			const api = createSageClient({ baseUrl: 'http://127.0.0.1:8000' });
			await api.listAllClients();
			await api.createStandaloneClient({ name: 'Solo Client', workspace_id: null });
			await api.updateClient('cl-1', { workspace_id: 'ws-2' });
			await api.listAllProjects({ workspace_id: 'ws-2' });
			await api.createStandaloneProject({ name: 'Solo Project', workspace_id: null });
			await api.updateProject('pr-1', { workspace_id: 'ws-2', client_id: 'cl-1' });

			expect(calls.map((c) => `${c.method} ${c.url}`)).toEqual([
				'GET http://127.0.0.1:8000/api/v1/clients',
				'POST http://127.0.0.1:8000/api/v1/clients',
				'PATCH http://127.0.0.1:8000/api/v1/clients/cl-1',
				'GET http://127.0.0.1:8000/api/v1/projects?workspace_id=ws-2',
				'POST http://127.0.0.1:8000/api/v1/projects',
				'PATCH http://127.0.0.1:8000/api/v1/projects/pr-1'
			]);
			expect(JSON.parse(calls[5].body ?? '{}')).toEqual({
				workspace_id: 'ws-2',
				client_id: 'cl-1'
			});
		} finally {
			globalThis.fetch = originalFetch;
		}
	});
});
