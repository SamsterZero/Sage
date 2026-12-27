import pino, { type DestinationStream, type Logger } from 'pino';

const REDACTED_PATHS = [
	'apiKey',
	'api_key',
	'token',
	'secret',
	'password',
	'authorization',
	'*.apiKey',
	'*.api_key',
	'*.token',
	'*.secret',
	'*.password',
	'*.authorization'
];

export function isProductionMode(): boolean {
	if (typeof import.meta !== 'undefined' && import.meta.env) {
		if (typeof import.meta.env.PROD === 'boolean') {
			return import.meta.env.PROD;
		}
		if (import.meta.env.MODE === 'production') {
			return true;
		}
	}
	if (typeof process !== 'undefined' && process.env) {
		return process.env.NODE_ENV === 'production';
	}
	return false;
}

export function createLogger(options?: {
	production?: boolean;
	destination?: DestinationStream;
}): Logger {
	const isProd = options?.production ?? isProductionMode();
	const level = isProd ? 'error' : 'debug';

	const config: pino.LoggerOptions = {
		name: 'sage-ui',
		level,
		redact: {
			paths: REDACTED_PATHS,
			censor: '***REDACTED***'
		},
		browser: {
			asObject: false
		}
	};

	return options?.destination ? pino(config, options.destination) : pino(config);
}

export const logger = createLogger();
