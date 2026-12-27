import { ApiError } from './api';

const UUID_PATTERN = /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/i;

function looksTechnical(msg: string): boolean {
	return (
		/^HTTP\s+\d{3}$/i.test(msg) ||
		/^(TypeError|SyntaxError|ReferenceError|RangeError|Error):/i.test(msg) ||
		UUID_PATTERN.test(msg) ||
		msg.includes('ECONNREFUSED') ||
		msg.includes('ERR_CONNECTION_REFUSED') ||
		msg.includes('Failed to fetch') ||
		msg.includes('NetworkError') ||
		msg.includes('fetch failed') ||
		msg.includes('Load failed') ||
		msg.includes('Traceback') ||
		msg.includes('pydantic')
	);
}

export function toUserErrorMessage(
	err: unknown,
	fallback = 'Something went wrong. Please try again.'
): string {
	const raw = err instanceof Error ? err.message.trim() : '';
	const lower = raw.toLowerCase();

	if (
		lower.includes('failed to fetch') ||
		lower.includes('networkerror') ||
		lower.includes('load failed') ||
		lower.includes('econnrefused') ||
		lower.includes('err_connection_refused') ||
		lower.includes('fetch failed')
	) {
		return 'Unable to reach the SAGE server. Please make sure the backend is running and try again.';
	}

	if (
		raw.includes('ModelConfiguration not found: providers') ||
		raw.includes('ModelConfiguration not found: assignments')
	) {
		return 'Your backend API needs a restart to enable the latest AI provider endpoints. Restart the backend server and try again.';
	}

	if (err instanceof ApiError) {
		if (err.status === 401 || err.status === 403) {
			return 'Access denied. Please check your API key in Settings.';
		}
		if (err.status === 404) {
			return 'The requested item could not be found. It may have been moved or deleted.';
		}
		if (err.status === 413) {
			return 'The uploaded file is too large to process.';
		}
		if (err.status === 422) {
			if (!raw || looksTechnical(raw)) {
				return 'Please check the entered information and try again.';
			}
			return raw;
		}
		if (err.status >= 500) {
			return 'The server ran into an unexpected problem. Please try again in a moment.';
		}
		if (err.status === 409 && (!raw || looksTechnical(raw))) {
			return 'This item already exists or conflicts with an existing record.';
		}
	}

	if (
		(err instanceof Error && err.name === 'AbortError') ||
		lower.includes('timed out') ||
		lower.includes('timeout')
	) {
		return 'The request took too long and timed out. Please try again.';
	}

	if (!raw || looksTechnical(raw)) {
		return fallback;
	}

	return raw;
}

export function formatRunErrorMessage(rawMessage: string, status?: string): string {
	const trimmed = rawMessage.trim();
	if (status === 'rejected' || trimmed === 'Artifact rejected by reviewer') {
		return trimmed || 'Artifact rejected by reviewer.';
	}

	const lower = trimmed.toLowerCase();
	if (
		lower.includes('connection refused') ||
		lower.includes('unreachable') ||
		lower.includes('connecterror') ||
		lower.includes('failed to connect') ||
		lower.includes('econnrefused')
	) {
		return "Couldn't connect to the AI model. Check that the provider is running and reachable in AI Providers.";
	}
	if (
		lower.includes('401') ||
		lower.includes('403') ||
		lower.includes('unauthorized') ||
		lower.includes('authentication') ||
		lower.includes('invalid api key')
	) {
		return 'Authentication with the AI provider failed. Check your API key in AI Providers.';
	}
	if (lower.includes('timed out') || lower.includes('timeout')) {
		return 'The AI model took too long to respond. Please try again or switch to a faster model.';
	}
	if (lower.includes('not found') && lower.includes('model')) {
		return 'The selected AI model could not be found on the provider. Verify the model name in AI Providers.';
	}
	return 'The analysis run could not be completed. Check your AI provider settings and try again.';
}
