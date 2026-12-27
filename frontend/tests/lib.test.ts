import { describe, expect, test } from 'bun:test';
import { ApiError, createSageClient } from '../src/lib/api';
import { computeJsonDiff, statusBadgeClass } from '../src/lib/diff';
import { manualSourceSchema, modelCreateSchema, workspaceCreateSchema } from '../src/lib/schemas';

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
});
