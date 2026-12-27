import { z } from 'zod';

export const workspaceCreateSchema = z.object({
	name: z.string().trim().min(1, 'Workspace name is required').max(120),
	slug: z
		.string()
		.trim()
		.regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, 'Slug must be lowercase alphanumeric with hyphens')
		.optional()
		.or(z.literal(''))
});

export const clientCreateSchema = z.object({
	name: z.string().trim().min(1, 'Client name is required').max(120),
	notes: z.string().trim().optional()
});

export const projectCreateSchema = z.object({
	name: z.string().trim().min(1, 'Project name is required').max(160),
	description: z.string().trim().optional(),
	client_id: z.string().nullable().optional()
});

export const manualSourceSchema = z.object({
	name: z.string().trim().min(1, 'Source title is required').max(200),
	content: z.string().trim().min(1, 'Problem description cannot be empty')
});

export const modelCreateSchema = z.object({
	name: z.string().trim().min(1, 'Provider name is required').max(120),
	provider_type: z
		.enum([
			'ollama',
			'llamacpp',
			'lmstudio',
			'vllm',
			'openai',
			'anthropic',
			'gemini',
			'openai_compatible'
		])
		.default('ollama'),
	runtime_mode: z.enum(['external', 'managed']).default('external'),
	endpoint: z
		.string()
		.trim()
		.url('Endpoint must be a valid HTTP or HTTPS URL')
		.refine((val) => val.startsWith('http://') || val.startsWith('https://'), {
			message: 'Endpoint must use http:// or https://'
		}),
	model_identifier: z.string().trim().min(1, 'Model identifier is required'),
	context_window: z.coerce.number().int().min(512, 'Context window must be at least 512'),
	is_default: z.boolean(),
	api_key: z.string().trim().optional(),
	secret_ref: z.string().trim().optional()
});

export const apiSettingsSchema = z.object({
	apiUrl: z
		.string()
		.trim()
		.refine((val) => !val || val.startsWith('http://') || val.startsWith('https://'), {
			message: 'API URL must start with http:// or https://'
		}),
	apiKey: z.string().trim()
});

export const problemIntakeSchema = z
	.object({
		title: z.string().trim().max(160).optional(),
		description: z.string().trim().optional(),
		fileCount: z.number().int().min(0)
	})
	.refine((val) => Boolean(val.description?.trim()) || val.fileCount > 0, {
		message: 'Provide a problem description or upload at least one document'
	});
