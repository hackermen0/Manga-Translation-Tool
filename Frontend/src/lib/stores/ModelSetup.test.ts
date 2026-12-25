import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { modelSetup, secondsLeft, timeLeft } from './ModelSetup.svelte';

const answer = (state: string, done = 0, problem = '') => ({
	ok: true,
	json: async () => ({ state, problem, parts: [{ label: 'Reader', done, total: 200 }] })
});

describe('model setup', () => {
	const fetchMock = vi.fn();

	beforeEach(() => {
		vi.useFakeTimers();
		vi.stubGlobal('fetch', fetchMock);
		fetchMock.mockReset();
		modelSetup.status = null;
	});
	afterEach(() => {
		vi.useRealTimers();
		vi.unstubAllGlobals();
	});

	it('stays out of the way when every model is there', async () => {
		fetchMock.mockResolvedValue(answer('ready', 200));
		await modelSetup.check();
		await vi.advanceTimersByTimeAsync(10_000);
		expect(modelSetup.isNeeded).toBe(false);
		expect(fetchMock).toHaveBeenCalledTimes(1);
	});

	it('starts the download and follows it to the end', async () => {
		fetchMock
			.mockResolvedValueOnce(answer('missing'))
			.mockResolvedValueOnce(answer('downloading', 50))
			.mockResolvedValueOnce(answer('downloading', 101))
			.mockResolvedValue(answer('ready', 200));
		await modelSetup.check();
		expect(fetchMock.mock.calls[1][1]).toEqual({ method: 'POST' });
		expect(modelSetup.percent).toBe(25);
		await vi.advanceTimersByTimeAsync(1000);
		expect(modelSetup.percent).toBe(50);
		await vi.advanceTimersByTimeAsync(1000);
		expect(modelSetup.isNeeded).toBe(false);
	});

	it('waits for a server that is still starting', async () => {
		fetchMock.mockRejectedValueOnce(new TypeError()).mockResolvedValue(answer('ready', 200));
		await modelSetup.check();
		expect(modelSetup.isNeeded).toBe(false);
		await vi.advanceTimersByTimeAsync(1000);
		expect(modelSetup.status?.state).toBe('ready');
	});

	it('stops at a problem until the user tries again', async () => {
		fetchMock.mockResolvedValue(answer('failed', 50, 'No internet'));
		await modelSetup.check();
		await vi.advanceTimersByTimeAsync(5000);
		expect(fetchMock).toHaveBeenCalledTimes(1);
		expect(modelSetup.status?.problem).toBe('No internet');

		fetchMock.mockResolvedValue(answer('ready', 200));
		await modelSetup.tryAgain();
		expect(fetchMock.mock.calls[1][1]).toEqual({ method: 'POST' });
		expect(modelSetup.isNeeded).toBe(false);
	});
});

describe('time left', () => {
	it('comes from the recent speed', () => {
		const samples = [
			{ at: 0, done: 100 },
			{ at: 5000, done: 600 }
		];
		expect(secondsLeft(samples, 1600)).toBe(10);
		expect(secondsLeft(samples.slice(0, 1), 1600)).toBeNull();
		expect(secondsLeft([samples[0], { at: 5000, done: 100 }], 1600)).toBeNull();
		expect(secondsLeft([], 1600)).toBeNull();
	});

	it('is rounded to something readable', () => {
		expect(timeLeft(20)).toBe('Less than a minute left');
		expect(timeLeft(70)).toBe('About 1 minute left');
		expect(timeLeft(600)).toBe('About 10 minutes left');
		expect(timeLeft(7000)).toBe('About 2 hours left');
	});
});
