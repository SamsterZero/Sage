import { describe, expect, test } from 'bun:test';
import { Writable } from 'node:stream';
import { createLogger } from './logger';

function captureLogs(production: boolean) {
	const lines: string[] = [];
	const stream = new Writable({
		write(chunk, _encoding, callback) {
			lines.push(chunk.toString().trim());
			callback();
		}
	});
	const log = createLogger({ production, destination: stream });
	return { log, lines };
}

describe('pino logger', () => {
	test('production mode emits only error logs and redacts secrets', () => {
		const { log, lines } = captureLogs(true);
		log.debug('debug hidden');
		log.info('info hidden');
		log.warn('warn hidden');
		log.error({ api_key: 'super-secret', detail: 'ok' }, 'error visible');

		expect(lines).toHaveLength(1);
		const parsed = JSON.parse(lines[0]);
		expect(parsed.msg).toBe('error visible');
		expect(parsed.level).toBe(50);
		expect(parsed.api_key).toBe('***REDACTED***');
		expect(parsed.detail).toBe('ok');
	});

	test('development mode emits debug/info/warn/error logs', () => {
		const { log, lines } = captureLogs(false);
		log.debug('d');
		log.info('i');
		log.warn('w');
		log.error('e');

		expect(lines).toHaveLength(4);
	});
});
