import { describe, expect, test } from 'bun:test';
import { ApiError } from './api';
import { formatRunErrorMessage, toUserErrorMessage } from './errors';

describe('user-friendly error formatting', () => {
	test('maps network and timeout errors to friendly messages', () => {
		expect(toUserErrorMessage(new TypeError('Failed to fetch'))).toContain(
			'Unable to reach the SAGE server'
		);
		const abortErr = new Error('The operation was aborted');
		abortErr.name = 'AbortError';
		expect(toUserErrorMessage(abortErr)).toContain('timed out');
		expect(toUserErrorMessage(new ApiError(422, 'Unsupported file extension: .timeout'))).toBe(
			'Unsupported file extension: .timeout'
		);
	});

	test('maps ApiError status codes and hides raw UUIDs or HTTP codes', () => {
		expect(toUserErrorMessage(new ApiError(500, 'HTTP 500'))).toContain('unexpected problem');
		expect(
			toUserErrorMessage(
				new ApiError(404, 'Project not found: 550e8400-e29b-41d4-a716-446655440000')
			)
		).toContain('could not be found');
		expect(toUserErrorMessage(new ApiError(401, 'Unauthorized'))).toContain('API key');
		expect(
			toUserErrorMessage(new ApiError(404, 'ModelConfiguration not found: providers'))
		).toContain('backend API needs a restart');
	});

	test('preserves clean human-readable messages', () => {
		expect(toUserErrorMessage(new Error('Workspace name cannot be empty'))).toBe(
			'Workspace name cannot be empty'
		);
	});

	test('formats run errors and preserves reviewer rejection notes', () => {
		expect(formatRunErrorMessage('Please include SLA metrics', 'rejected')).toBe(
			'Please include SLA metrics'
		);
		expect(formatRunErrorMessage('Artifact rejected by reviewer')).toBe(
			'Artifact rejected by reviewer'
		);
		expect(formatRunErrorMessage('httpx.ConnectError: [Errno 111] Connection refused')).toContain(
			"Couldn't connect to the AI model"
		);
		expect(formatRunErrorMessage('401 Unauthorized: invalid api key')).toContain(
			'Authentication with the AI provider failed'
		);
		expect(formatRunErrorMessage('Some internal traceback')).toContain(
			'analysis run could not be completed'
		);
	});
});
