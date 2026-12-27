import { describe, expect, it } from 'vitest';
import {
  chooseInitialProgress,
  clampPage,
  computeProgressBps,
  markLocalProgressSynced,
  progressStorageId,
  readLocalProgress,
  writeLocalProgress,
} from './progress.js';

describe('progress helpers', () => {
  it('scopes local progress keys by user and asset', () => {
    expect(progressStorageId('user-a', 'asset-1')).toBe('user-a:asset-1');
    expect(progressStorageId('user-b', 'asset-1')).toBe('user-b:asset-1');
    expect(progressStorageId('user-a', null)).toBeNull();
  });

  it('clamps pages and computes basis points', () => {
    expect(clampPage(0, 10)).toBe(1);
    expect(clampPage(99, 10)).toBe(10);
    expect(computeProgressBps(1, 1)).toBe(10000);
    expect(computeProgressBps(1, 10)).toBe(0);
    expect(computeProgressBps(10, 10)).toBe(10000);
    expect(computeProgressBps(5, 9)).toBe(5000);
  });

  it('mirrors progress in localStorage keyed by asset', () => {
    expect(readLocalProgress('asset-a')).toBeNull();
    writeLocalProgress('asset-a', {
      page: 12,
      progressBps: 3400,
      updatedAt: 1000,
      pendingSync: true,
    });
    expect(readLocalProgress('asset-a')).toEqual({
      page: 12,
      progressBps: 3400,
      updatedAt: 1000,
      pendingSync: true,
    });
    expect(readLocalProgress('asset-b')).toBeNull();
  });

  it('only clears pendingSync when the synced snapshot is still current', () => {
    writeLocalProgress('asset-a', {
      page: 4,
      progressBps: 1000,
      updatedAt: 2000,
      pendingSync: true,
    });
    expect(markLocalProgressSynced('asset-a', 1500)).toBe(false);
    expect(readLocalProgress('asset-a').pendingSync).toBe(true);

    // Simulate a newer page while an older save was in flight.
    writeLocalProgress('asset-a', {
      page: 5,
      progressBps: 1500,
      updatedAt: 3000,
      pendingSync: true,
    });
    expect(markLocalProgressSynced('asset-a', 2000)).toBe(false);
    expect(readLocalProgress('asset-a').pendingSync).toBe(true);
    expect(markLocalProgressSynced('asset-a', 3000)).toBe(true);
    expect(readLocalProgress('asset-a').pendingSync).toBe(false);
    expect(readLocalProgress('asset-a').page).toBe(5);
  });

  it('prefers unsynced local progress, otherwise the newest source', () => {
    const server = {
      page: 30,
      progressBps: 5000,
      lastReadAt: '2026-01-02T00:00:00Z',
    };
    expect(chooseInitialProgress(server, null)).toEqual({
      page: 30,
      progressBps: 5000,
    });
    expect(chooseInitialProgress(null, null)).toEqual({ page: 1, progressBps: 0 });
    expect(
      chooseInitialProgress(server, {
        page: 4,
        progressBps: 100,
        updatedAt: Date.parse('2026-01-01T00:00:00Z'),
        pendingSync: true,
      })
    ).toMatchObject({ page: 4 });

    // Unsynced local progress (older clock) still wins: it hasn't reached the server.
    expect(
      chooseInitialProgress(server, {
        page: 7,
        progressBps: 200,
        updatedAt: Date.parse('2025-01-01T00:00:00Z'),
        pendingSync: true,
      })
    ).toMatchObject({ page: 7 });

    // Synced local progress loses to a newer server value.
    expect(
      chooseInitialProgress(server, {
        page: 8,
        progressBps: 300,
        updatedAt: Date.parse('2026-01-01T00:00:00Z'),
        pendingSync: false,
      })
    ).toMatchObject({ page: 30 });

    // ...and wins when the local mirror is newer than the server record.
    expect(
      chooseInitialProgress(server, {
        page: 44,
        progressBps: 8000,
        updatedAt: Date.parse('2026-02-01T00:00:00Z'),
        pendingSync: false,
      })
    ).toMatchObject({ page: 44 });
  });
});
